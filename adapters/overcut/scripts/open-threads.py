"""Read-only supplement to green CI. Emit identifiers, never reviewer text."""


def read_threads(owner, name, number, cursor):
    query = """query($owner:String!, $name:String!, $number:Int!, $cursor:String) {
      repository(owner:$owner,name:$name) { pullRequest(number:$number) {
        headRefOid reviewThreads(first:100,after:$cursor) {
          nodes { id isResolved isOutdated } pageInfo { hasNextPage endCursor }
        }
      } }
    }"""
    params = dict(owner=owner, name=name, number=int(number), cursor=cursor)
    connection = http.client.HTTPSConnection("api.github.com", timeout=20)
    try:
        connection.request("POST", "/graphql", json.dumps(dict(query=query, variables=params)),
                           {"Authorization": "Bearer " + token, "User-Agent": "oss-factory-ci",
                            "Content-Type": "application/json"})
        response = connection.getresponse()
        require(response.status == 200)
        return json.loads(response.read(1000000))
    finally:
        connection.close()


def open_threads(fetch, repo, number, head):
    active, seen, cursors = [], set(), set()
    cursor = None
    owner, name = repo.split("/")
    for _ in range(25):
        data = fetch(owner, name, number, cursor)
        require(not data.get("errors"))
        pull = data["data"]["repository"]["pullRequest"]
        require(pull["headRefOid"] == head)
        page = pull["reviewThreads"]
        require(isinstance(page["nodes"], list))
        for row in page["nodes"]:
            key = row["id"]
            require(re.fullmatch("[A-Za-z0-9_-]{1,128}", key) and key not in seen)
            seen.add(key)
            require(type(row["isResolved"]) is bool and type(row["isOutdated"]) is bool)
            if not row["isResolved"] and not row["isOutdated"]:
                active.append(key)
        info = page["pageInfo"]
        if info["hasNextPage"] is False:
            return active
        cursor = info["endCursor"]
        require(info["hasNextPage"] is True and isinstance(cursor, str) and cursor and cursor not in cursors)
        cursors.add(cursor)
    raise ValueError("Incomplete review history")
