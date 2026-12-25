"""Private notes are fetched on demand; the study database keeps references."""
import hashlib
import json
import os
import re
from uuid import uuid4

import httpx
from fastapi import HTTPException, Request

from .db import transaction


def require(value, detail, code=422):
    if not value:
        raise HTTPException(code, detail)


def request_api(method, resource, **options):
    url = os.getenv("GOPOST_MEMOS_API", "").rstrip("/")
    token = os.getenv("GOPOST_MEMOS_TOKEN")
    require(url.startswith("https://") and token, "Memos 未配置，请提供 HTTPS API 根地址与授权", 503)
    try:
        res = httpx.request(method, url+resource, headers={"Authorization":"Bearer "+token},
                            timeout=6, follow_redirects=False, **options)
        res.raise_for_status()
        return res.json()
    except (httpx.HTTPError, ValueError) as exc:
        code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else 502
        raise HTTPException(502, f"Memos 请求失败 ({code})，请检查连接或授权") from None


def remote(method, suffix="", **options):
    return request_api(method, "/memos"+suffix, **options)


def owner():
    uid = request_api("GET", "/auth/me").get("user", {}).get("name")
    require(uid and uid.startswith("users/"), "无法确认 Memos 账号", 502)
    return uid


def revision(item):
    # Some Memos deployments preserve updateTime across content-only patches.
    return hashlib.sha256(item["content"].encode()).hexdigest()


def managed(memo):
    return re.search(r"(?<!\S)#GoPost(?=/|\s|$)", memo.get("content",""))


def note(name):
    require(isinstance(name,str) and re.fullmatch(r"memos/[\w-]+", name), "笔记 ID 无效")
    item = remote("GET", "/"+name.split("/")[1])
    require(managed(item) and item.get("creator") == owner(), "仅允许访问本账号的 GoPost 笔记", 403)
    item["revision"] = revision(item)
    return item


def mount(app, path, identity, authorize, now, insert, Task, summary):
    def access(request):
        with transaction(path, write=True) as db:
            return authorize(db,identity(request),"notes")

    @app.get("/api/v1/memory/{tool}")
    def read(tool: str, request: Request, q: str="", tag: str="", page: str="", name: str="", task_id: str=""):
        access(request)
        if tool == "get_memo":
            return note(name)
        if tool == "search_memos":
            params = {"pageSize":50}
            if page:
                params["pageToken"] = page
            data = remote("GET", params=params)
            uid = owner()
            items = [m for m in data.get("memos",[]) if m.get("creator")==uid and managed(m) and q.casefold() in m["content"].casefold()
                     and (not tag or "#GoPost/"+tag in m["content"])]
            return {"items":items,"next":data.get("nextPageToken",""),"synced":now()}
        with transaction(path) as db:
            if tool == "get_task_memos":
                return [r[0] for r in db.execute("SELECT memo FROM memo_links WHERE task_id=?", (task_id,))]
            if tool == "inbox":
                return [dict(r) for r in db.execute("SELECT * FROM inbox ORDER BY stamp DESC")]
            if tool == "reports":
                return [dict(r) for r in db.execute("SELECT * FROM reports ORDER BY stamp DESC")]
        raise HTTPException(404,"未知工具")

    @app.post("/api/v1/memory/{tool}")
    def write(tool: str, data: dict, request: Request):
        agent, actor = access(request)
        key = request.headers.get("Idempotency-Key","")
        require(0 < len(key) <= 128, "需要幂等键")
        content = data.get("content","")
        name = data.get("name")
        task = data.get("task_id")
        source = data.get("inbox_id")
        require(isinstance(content,str) and len(content)<=50000, "内容无效")
        require(all(v is None or isinstance(v,str) for v in (name,task,source)), "标识无效")
        fingerprint = hashlib.sha256(json.dumps([tool,data],sort_keys=True).encode()).hexdigest()
        with transaction(path, write=True) as db:
            old = db.execute("SELECT * FROM note_ops WHERE agent=? AND key=?", (agent,key)).fetchone()
            if old:
                require(old["fingerprint"]==fingerprint,"幂等键冲突",409)
                require(old["memo"],"上次写入结果待核实，请先检查 Memos",409)
                return json.loads(old["memo"])
            if source:
                row = db.execute("SELECT * FROM inbox WHERE id=?", (source,)).fetchone()
                require(row,"找不到收件箱记录",404)
                content = row["body"]
                require(not row["memo"],"已经转换",409)
            if task:
                require(db.execute("SELECT 1 FROM tasks WHERE id=? AND deleted_at IS NULL",(task,)).fetchone(),"任务不存在",404)
            if tool == "capture":
                require(content.strip(),"内容不能为空")
                result = {"id":str(uuid4())}
                db.execute("INSERT INTO inbox(id,body,stamp) VALUES (?,?,?)",(result["id"],content,now()))
            elif tool == "link_memo_to_task":
                require(task and name,"缺少任务或笔记")
                if data.get("unlink") is True:
                    db.execute("DELETE FROM memo_links WHERE task_id=? AND memo=?", (task,name))
                else:
                    note(name)
                    db.execute("INSERT OR IGNORE INTO memo_links VALUES (?,?)",(task,name))
                result = {"name":name}
            else:
                require(tool in ("create_memo","update_memo","archive_report"),"未知工具",404)
                require(content.strip(),"请输入正文")
                if tool == "archive_report":
                    kind = data.get("kind","每日学习记录")
                    require(kind in ("每日学习记录","每周学习小结","每月学习复盘","阶段性学习总结","模拟考试分析"),"报告类型无效")
                    start,end = data.get("start"),data.get("end")
                    require(isinstance(start,str) and isinstance(end,str) and start<=end,"请选择日期范围")
                    rows = [dict(r) for r in db.execute("SELECT * FROM tasks WHERE deleted_at IS NULL AND skipped=0 AND scheduled_for BETWEEN ? AND ?",(start,end))]
                    stats = summary(rows)
                    content = f"# {kind} {start} 至 {end}\n\n完成 {stats['done']}/{stats['total']}，预计 {stats['planned']} 分钟，实际 {stats['minutes']} 分钟。\n\n"+content+"\n\n#GoPost/Review"
                db.execute("INSERT INTO note_ops VALUES (?,?,?,NULL)",(agent,key,fingerprint))
                result = None
            if result:
                db.execute("INSERT INTO note_ops VALUES (?,?,?,?)",(agent,key,fingerprint,json.dumps(result)))
                return result
        if tool == "update_memo":
            current = note(name)
            require(current.get("updateTime") and current["updateTime"] == data.get("updateTime"),"远端已修改，请重新读取",409)
            require(current["revision"] == data.get("revision"), "笔记正文已变化，请重新读取", 409)
            require(current.get("visibility")=="PRIVATE","仅支持私有笔记",403)
            if data.get("replace") is not True:
                content = current["content"]+"\n\n"+content
        if not managed({"content":content}):
            content += "\n\n#GoPost"
        body = {"content":content,"visibility":"PRIVATE"}
        if tool == "update_memo":
            body["name"] = name
            saved = remote("PATCH","/"+name.split("/")[1],json=body,params={"updateMask":"content"})
        else:
            saved = remote("POST",json=body)
        name = saved.get("name")
        require(isinstance(name,str) and re.fullmatch(r"memos/[\w-]+",name),"远端返回格式异常",502)
        result = {"name":name,"updateTime":saved.get("updateTime"),"revision":revision(saved)}
        with transaction(path,write=True) as db:
            if task:
                db.execute("INSERT OR IGNORE INTO memo_links VALUES (?,?)",(task,name))
            if source:
                db.execute("UPDATE inbox SET memo=? WHERE id=?",(name,source))
            if tool=="archive_report":
                db.execute("INSERT INTO reports VALUES (?,?,?,?)",(name,kind,json.dumps(stats),now()))
            db.execute("UPDATE note_ops SET memo=? WHERE agent=? AND key=?",(json.dumps(result),agent,key))
        return result
