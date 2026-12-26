# Post only after a verified authorization. Do not send GitHub error text or other PR data.
report_outcome() {
  local result=$1 detail=$2 commit=$3 payload status
  [[ -n "${authorized:-}" && "$head" =~ ^[0-9a-f]{40}$ ]] || return 0
  case "$result" in
    merged)
      [[ "$commit" =~ ^[0-9a-f]{40}$ ]] || return 1
      detail="Merged into $target_branch at $commit." ;;
    waiting|stale|blocked)
      [[ "$detail" != "GitHub rejected the merge"* ]] || detail="GitHub rejected the merge. Check branch protections and mergeability."
      detail="No merge confirmed. $detail" ;;
    *) return 1 ;;
  esac
  payload=$(jq -nc --arg body "**PR to Merge · $result** on $head. $detail" '{body:$body}') || return 1
  status=$(github POST "$repo/issues/$PR_NUMBER/comments" --header 'Content-Type: application/json' --data "$payload") || return 1
  [[ "$status" == 201 ]]
}
