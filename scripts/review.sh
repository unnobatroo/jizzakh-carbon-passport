#!/usr/bin/env bash
# Second opinion from Gemini, through Google's Antigravity CLI (`agy`) and the signed-in Google plan.
# It only reads and prints findings: nothing is posted. Some findings are wrong, so check each one
# against the code. Adapted from Paper Trail's scripts/ops/review_pr.sh.
#
#   scripts/review.sh 9                       a pull request
#   scripts/review.sh origin/main..my-branch  any two commits
#   scripts/review.sh --all etl api           whole files as they are on main, or on the commit in REF=...
#   scripts/review.sh --ask FOLDER "..."      talk about a review; it prints its folder
#
# MODEL=... picks another model (`agy models`).
#
# Gemini sees a throwaway copy of tracked files, never this checkout, so an untracked .env can't reach
# it. The copy sits in subfolders because agy loads AGENTS.md, hooks and skills from its start folder,
# and a change must not bring its own.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
model=${MODEL:-gemini-4-neon-high}
target=${1:?usage: review.sh PR | BASE..HEAD | --all PATH... | --ask FOLDER QUESTION}

ask() { # prompt, then extra agy arguments; the answer lands in answer.json
  local prompt=$1; shift
  agy -p "$prompt" --model "$model" --settings settings.json --sandbox --output-format json \
    --print-timeout 20m "$@" </dev/null >answer.json 2>errors.txt || true
  # agy can exit 0 without an answer, so the answer itself is what counts
  if ! jq -e '.status == "SUCCESS"' answer.json >/dev/null 2>&1; then
    echo "No answer from agy." >&2
    cat errors.txt answer.json >&2
    exit 1
  fi
}

if [ "$target" = --ask ]; then
  cd "${2:?folder of an earlier review}"
  ask "${3:?question}" --conversation "$(cat conversation.txt)"
  jq -r '.response' answer.json
  exit
fi

cd "$here/.."
work=$(mktemp -d)
mkdir "$work/code" "$work/rules"
skip=(':!data' ':!.claude' ':!.mcp.json' ':!web/public' ':!*.lock' ':!*package-lock.json')
git fetch --quiet origin main

if [ "$target" = --all ]; then
  shift
  head=$(git rev-parse "${REF:-origin/main}^{commit}")
  git ls-tree -r --name-only "$head" -- "${@:?paths to review}" |
    { grep -vE '^(data|\.claude|web/public)/|^\.mcp\.json$|\.lock$|package-lock\.json$|\.(webp|jpg|png|svg|zip)$' || true; } | sort >"$work/changed-files.txt"
  echo "No change: review these files as they stand. Any fault counts, old ones too." >"$work/description.md"
  job="Read every file in changed-files.txt"
else
  if [[ $target == *..* ]]; then
    head=$(git rev-parse "${target##*..}^{commit}")
    base=$(git merge-base "${target%%..*}" "$head")
    git log --format='# %s%n%n%b' "$base..$head" >"$work/description.md"
  else
    git fetch --quiet origin "refs/pull/$target/head"
    head=$(git rev-parse FETCH_HEAD)
    # a merged pull request's head is part of main, so ask GitHub where it started
    base=$(git merge-base "$(gh pr view "$target" --json baseRefOid --jq .baseRefOid)" "$head")
    gh pr view "$target" --json title,body --jq '"# \(.title)\n\n\(.body)"' >"$work/description.md"
  fi
  git diff "$base" "$head" -- . "${skip[@]}" >"$work/changes.diff"
  git diff --name-only --diff-filter=d "$base" "$head" -- . "${skip[@]}" | sort >"$work/changed-files.txt"
  job="First read all of changes.diff and every file in changed-files.txt"
fi
[ -s "$work/changed-files.txt" ] || [ -s "$work/changes.diff" ] || { echo "Nothing to review in $target." >&2; exit 1; }

git archive "$head" -- . ':!.claude' ':!.mcp.json' ':!web/public' | tar -x -C "$work/code"
# the rules come from main, so a change can't loosen its own review
git show origin/main:scripts/review_rules.md >"$work/AGENTS.md" 2>/dev/null || cp "$here/review_rules.md" "$work/AGENTS.md"
git archive origin/main CLAUDE.md PRODUCT.md discovery/03-architecture-and-plan.md | tar -x -C "$work/rules"

cat >"$work/settings.json" <<'JSON'
{
  "toolPermission": "request-review",
  "allowNonWorkspaceAccess": false,
  "useG1Credits": false,
  "permissions": {
    "deny": ["command(*)", "write_file(*)", "read_url(*)", "execute_url(*)",
             "download_url(*)", "mcp(*)", "read_file(/Users)", "read_file(/home)"]
  }
}
JSON

cat >"$work/schema.json" <<'JSON'
{
  "type": "object",
  "required": ["files_reviewed", "findings"],
  "properties": {
    "files_reviewed": {"type": "array", "items": {"type": "string"}},
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["severity", "file", "line", "title", "failure", "evidence", "fix"],
        "properties": {
          "severity": {"type": "string", "enum": ["critical", "major", "minor", "nit"]},
          "file": {"type": "string"},
          "line": {"type": "integer"},
          "title": {"type": "string"},
          "failure": {"type": "string", "description": "what input arrives or what a user does, what goes wrong, and which figure it changes"},
          "evidence": {"type": "string", "description": "the code read to confirm it, with file and line, callers included"},
          "fix": {"type": "string"}
        }
      }
    }
  }
}
JSON

# find-bugs, by Sentry (Apache-2.0): https://github.com/getsentry/skills, pinned to a version that was read
mkdir -p "$work/.agents/skills/find-bugs"
gh api -H 'Accept: application/vnd.github.raw' \
  'repos/getsentry/skills/contents/skills/find-bugs/SKILL.md?ref=6bc9c0e69772c3511c424a063e78f396566927dd' \
  >"$work/.agents/skills/find-bugs/SKILL.md"

cd "$work"
echo "Folder: $work"
ask "Review the files in this folder by the rules in AGENTS.md, and work through the phases of the
find-bugs skill. Skip its git commands, and report in the given schema instead of its output format.

$job. Then answer the nine questions of AGENTS.md for each file. Then try to disprove what you
found, and report every finding that stands. Use paths as they are in changed-files.txt, and line
numbers from code/." --json-schema schema.json
jq -r '.conversation_id' answer.json >conversation.txt
cp answer.json review.json
if ! jq -e '.structured_output.findings | type == "array"' review.json >/dev/null; then
  echo "No review: the answer has no findings list." >&2
  cat review.json >&2
  exit 1
fi

echo "Review of $target at ${head:0:7} by $model"
jq -r '.structured_output.findings | sort_by(.severity as $s | ["critical","major","minor","nit"] | index($s))
  | if length == 0 then "\nNo findings." else .[] |
    "\n[\(.severity)] \(.file):\(.line)  \(.title)\n  goes wrong: \(.failure)\n  evidence: \(.evidence)\n  fix: \(.fix)" end' review.json
skipped=$(jq -r '.structured_output.files_reviewed[]' review.json | sort | comm -23 changed-files.txt -)
if [ -n "$skipped" ]; then printf '\nNot reviewed, by its own account:\n%s\n' "$skipped"; fi
jq -r '"\n\(.duration_seconds | round) s, \(.usage.total_tokens) tokens"' review.json
