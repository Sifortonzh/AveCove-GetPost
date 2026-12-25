from test_api import client_for, HEADERS, PASSWORD, PAYLOAD
from backend import memory


def test_memory(tmp_path,monkeypatch):
    monkeypatch.delenv("GOPOST_MEMOS_API",raising=False)
    with client_for(tmp_path/"db") as c:
        root="/api/v1/memory/"
        assert c.get(root+"inbox").status_code==401
        c.post("/api/login",headers=HEADERS,json={"password":PASSWORD})
        def write(tool,data,key):
            return c.post(root+tool,headers={**HEADERS,"Idempotency-Key":key},json=data)
        assert c.get(root+"search_memos").status_code==503
        source=write("capture",{"content":"quick"},"capture").json()["id"]
        added=c.post("/api/v1/create_tasks",headers={**HEADERS,"Idempotency-Key":"convert"},json={"tasks":[PAYLOAD],"inbox_id":source}).json()
        uid=added[0]["id"]
        assert c.get(root+"inbox").json()[0]["task_id"]==uid
        monkeypatch.setattr(memory,"owner",lambda:"users/self")
        calls=[]
        def fake(method,suffix="",**options):
            calls.append(method)
            memo=dict(creator="users/self",content="test #GoPost/306",name="memos/one",updateTime="t",visibility="PRIVATE")
            if method=="POST":
                assert options["json"]["visibility"]=="PRIVATE"
            if method=="GET" and not suffix:
                return dict(memos=[memo,dict(content="unrelated"),dict(creator="users/other",content="private #GoPost/306")])
            return memo
        monkeypatch.setattr(memory,"remote",fake)
        assert len(c.get(root+"search_memos").json()["items"])==1
        payload={"content":"quick","task_id":uid}
        for _ in range(2):
            assert write("create_memo",payload,"save").status_code==200
        assert calls.count("POST")==1
        assert c.get(root+"get_task_memos?task_id="+uid).json()==["memos/one"]
        edit=dict(content="new",name="memos/one",updateTime="old")
        assert write("update_memo",edit,"stale").status_code==409
        fresh=c.get(root+"get_memo",params={"name":"memos/one"}).json()
        assert write("update_memo",dict(edit,updateTime="t",revision="old"),"collision").status_code==409
        assert write("update_memo",dict(edit,updateTime="t",revision=fresh["revision"]),"patch").status_code==200
        assert write("archive_report",dict(content="review",start="2026-01-01",end="2026-12-31"),"report").status_code==200
        assert len(c.get(root+"reports").json())==1
