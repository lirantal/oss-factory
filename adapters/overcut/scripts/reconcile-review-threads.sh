# Resolve only verified earlier bot threads selected by the semantic review fixer.
reconcile_review_threads() {
  local ids=$1 payload code response_json thread row comment_id latest latest_auth
  local query='query($owner:String!,$name:String!,$number:Int!) {
    repository(owner:$owner,name:$name) { pullRequest(number:$number) {
      headRefOid reviewThreads(first:100) { pageInfo { hasNextPage }
        nodes { id isResolved isOutdated comments(first:1) { totalCount nodes { url } } }
      }
    } }
  }'
  local mutation='mutation($id:ID!) { resolveReviewThread(input:{threadId:$id}) { thread { id isResolved } } }'
  [[ "$(jq length <<< "$ids")" -gt 0 ]] || return 0
  # Fetch the current thread from the original PR for every write. Stop on partial evidence.
  while read -r comment_id; do
    [[ "$comment_id" =~ ^[1-9][0-9]*$ ]] || return 1
    latest=$(get "$pull") || return 1
    eligible "$latest" || return 1
    latest_auth=$(authorized_at "$latest") || return 1
    [[ "$latest_auth" == "$authorized" ]] && approval || return 1
    row=$(get "$repo/pulls/comments/$comment_id") || return 1
    jq -e --argjson id "$comment_id" --arg head "$head" --arg target "$repo/pulls/$PR_NUMBER" '
      .id == $id and .pull_request_url == $target and .user.login == "overcut-ai[bot]" and
      .user.type == "Bot" and .user.id == 214991067 and .original_commit_id != $head and
      .in_reply_to_id == null and (.body | test("^\\[(BLOCKER|MAJOR|MINOR|NIT)\\]"))
    ' <<< "$row" >/dev/null || return 1
    payload=$(jq -nc --arg q "$query" --arg owner "$owner" --arg name "$name" --argjson num "$PR_NUMBER" '
      {query:$q,variables:{owner:$owner,name:$name,number:$num}}') || return 1
    code=$(github POST "$api/graphql" --header 'Content-Type: application/json' --data "$payload") || return 1
    [[ "$code" == 200 ]] || return 1
    response_json=$(jq -ce --arg head "$head" '
      select((.errors // []) == []) | .data.repository.pullRequest |
      select(.headRefOid == $head and .reviewThreads.pageInfo.hasNextPage == false) | .reviewThreads.nodes
    ' "$response") || return 1
    thread=$(jq -ce --arg url "https://github.com/$PR_REPO/pull/$PR_NUMBER#discussion_r$comment_id" '
      map(select(.comments.totalCount == 1 and (.comments.nodes | length) == 1
                 and .comments.nodes[0].url == $url)) | select(length == 1) | .[0]
    ' <<< "$response_json") || return 1
    if jq -e '.isResolved == true or .isOutdated == true' <<< "$thread" >/dev/null; then
      continue
    fi
    local thread_id
    thread_id=$(jq -er 'select(.isResolved == false and .isOutdated == false) | .id | select(type == "string" and length > 0)' <<< "$thread") || return 1
    payload=$(jq -nc --arg q "$mutation" --arg id "$thread_id" '{query:$q,variables:{id:$id}}') || return 1
    code=$(github POST "$api/graphql" --header 'Content-Type: application/json' --data "$payload") || return 1
    [[ "$code" == 200 ]] && jq -e --arg id "$thread_id" '
      (.errors // []) == [] and (.data.resolveReviewThread.thread | .id == $id and .isResolved == true)
    ' "$response" >/dev/null || return 1
  done < <(jq -r '.[]' <<< "$ids")
}
