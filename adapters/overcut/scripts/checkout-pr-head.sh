set -euo pipefail
export GIT_TERMINAL_PROMPT=0
[[ "$PR_REPO" =~ ^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$ && "$PR_REPO" != */. && "$PR_REPO" != */.. ]]
[[ "$PR_NUMBER" =~ ^[1-9][0-9]*$ ]]
git fetch --no-tags --depth=1 "https://github.com/$PR_REPO.git" "refs/pull/$PR_NUMBER/head"
head=$(git rev-parse FETCH_HEAD)
git -c core.hooksPath=/dev/null checkout --detach "$head"
git update-ref refs/overcut/reviewed-head "$head"
printf '{"head":"%s"}\n' "$head" > "$OC_OUTPUT_FILE"
