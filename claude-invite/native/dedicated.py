"""Check one invitation in a dedicated Chrome incognito window."""
import http.client
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit, urljoin

REASONS={
    "ok":"Claude báo đã áp dụng","dead":"Claude báo liên kết không khả dụng hoặc đã hết",
    "empty":"Thiếu mã sau /referral/ hoặc /ref/","missing":"Trang không tồn tại (404/410)",
    "otherpage":"Đích Claude không có đường dẫn vé hợp lệ",
    "outside":"Đích ngoài các tên miền hỗ trợ. Chưa xác minh được vé",
    "login":"Chỉ thấy đăng nhập, không có thông báo vé","limit":"Trang giới hạn yêu cầu",
    "challenge":"Cần xác minh trình duyệt","redirect":"Không xác định được đích của link rút gọn",
    "eligibility":"Tài khoản có thể không đủ điều kiện","duration":"Thời hạn hiển thị khác 7 ngày",
    "conflict":"Có cả hai thông báo","network":"Lỗi mạng khi tải trang",
    "timeout":"Hết thời gian chờ trang vé ổn định","notice":"Chưa thấy thông báo về vé trên trang đã tải",
    "window":"Không thấy cửa sổ Chrome riêng","unreadable":"Không đọc được nội dung trong Chrome riêng",
    "changed":"Chuyển sang mã vé khác","unknown":"Không đọc được kết quả kiểm tra",
}

def resolve(url,clean):
    seen=set()
    for _ in range(4):
        url=clean(url)
        if not url or url in seen:return None
        seen.add(url)
        u=urlsplit(url)
        if u.hostname=="claude.ai":return url
        conn=http.client.HTTPSConnection(u.hostname,timeout=5)
        try:
            conn.request("GET",u.path,headers={"Accept":"text/html"})
            response=conn.getresponse()
            if response.status==429: return "limit"
            if response.status in (401,403):return "challenge"
            if response.status in (404,410):return "missing"
            if response.status not in (301,302,303,307,308):return None
            location=response.getheader("Location")
            if not location:return None
            url=urljoin(url,location)
            target=urlsplit(url)
            if (target.scheme=="https" and target.netloc in ("claude.ai","www.claude.ai")
                and target.path in ("/ref","/ref/","/referral","/referral/")):
                return "empty"
            canonical=clean(url)
            if not canonical:
                if target.netloc in ("claude.ai","www.claude.ai"):return "otherpage"
                if target.hostname:return "outside"
                return None
            if canonical.startswith("https://claude.ai/"):return canonical
        finally:
            conn.close()
    return None

def destination(raw,clean):
    """Resolve only allowlisted shorteners. Never fetch a Claude page here."""
    url=clean(raw)
    if not url:return None,"redirect"
    if url.startswith("https://claude.ai/"):return url,None
    try:
        value=resolve(url,clean)
    except TimeoutError:return None,"timeout"
    except (OSError,http.client.HTTPException):return None,"network"
    except ValueError:return None,"redirect"
    if value in ("limit","challenge","empty","missing","outside","otherpage"):
        return None,value
    dest=clean(value)
    if dest and dest.startswith("https://claude.ai/"):return dest,None
    return None,"redirect"

def check_separate(raw,clean):
    code="unknown"
    signal=None
    dest=None
    try:
        dest,error=destination(raw,clean)
        if error:
            code=error
        else:
            out=subprocess.run(["pwsh.exe","-NoProfile","-NonInteractive","-File",str(Path(__file__).with_name("isolated.ps1"))],
                input=dest+"\n",text=True,encoding="utf-8",errors="replace",capture_output=True,timeout=27,
                creationflags=subprocess.CREATE_NO_WINDOW)
            m=re.search(r"^verdict=([a-z]+)$",out.stdout,re.M)
            if m and m[1] in REASONS:code=m[1]
            elif out.returncode:return {"halt":"Chrome riêng không mở được. Kiểm tra cài đặt Chrome và PowerShell 7."}
            evidence=re.search(r"^signal=(noRecord|guestValid|guestInvalid|contest|otherCampaign|conflict)$",out.stdout,re.M)
            if evidence:signal=evidence[1]
    except FileNotFoundError:
        return {"halt":"Cần PowerShell 7 để dùng Chrome riêng."}
    except (subprocess.TimeoutExpired, TimeoutError):
        code="timeout"
    except (OSError, http.client.HTTPException):
        code="network"
    except ValueError:
        code="redirect"
    state="broken" if code in ("empty","missing") else code if code in ("ok","dead","login") else "unknown"
    return {"state":state,"reason":REASONS[code],"signal":signal,
            "throttle":code in ("limit","challenge"),"dest":dest}
