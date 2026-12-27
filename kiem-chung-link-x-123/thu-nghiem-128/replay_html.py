"""Thử bộ đọc hiện tại và một phương án cục bộ. Không gửi yêu cầu mạng."""
import sys
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'claude-invite/native'))
from public_feeds import Links

class Trial(HTMLParser):
    """Mẫu thử cho đoạn HTML tĩnh, chưa dùng trên trang đang chạy."""
    def __init__(self):
        super().__init__()
        self.links=Links()
        self.values=self.links.values
        self.text=[]
        self.skip=None
    def flush(self):
        data=''.join(self.text).translate(str.maketrans({'“':' ', '”':' ', '\u200b':''}))
        self.links.handle_data(data)
        self.text.clear()
    def handle_starttag(self, tag, attrs):
        if self.skip or tag=='wbr':return
        self.flush()
        if tag=='a':
            url=dict(attrs).get('href')
            if url:
                self.links.add(url)
                self.skip='a'
        if tag in ('style','script'):self.skip=tag
    def handle_endtag(self, tag):
        if tag==self.skip:self.skip=None
        if tag!='wbr':self.flush()
    def handle_data(self, data):
        if not self.skip:self.text.append(data)
    def close(self):
        super().close()
        self.flush()

def run():
    url='https://claude.ai/referral/Offline12Q'
    tests=[
        ('Địa chỉ đầy đủ',url,True),
        ('Markdown',f'[ref]({url})',True),
        ('Dấu ngoặc kép cong',f'“{url}”',True),
        ('Rút gọn bằng dấu ba chấm',url[:-3]+'…',False),
        ('Nhãn rút gọn có dấu ba chấm',f'<a href="{url}">{url[:-3]}...</a>',True),
        ('Nhãn chỉ có phần đầu',f'<a href="{url}">{url[:-3]}</a>',True),
        ('Thẻ ngắt dòng',url[:-3]+'<wbr>'+url[-3:],True),
        ('Ký tự cách không độ rộng',url[:-3]+'\u200b'+url[-3:],True),
        ('Đường dẫn con',url+'/page',False),
        ('Tham số',url+'?utm_source=fixture',True),
        ('Chữ đúng nhưng đích ra ngoài',f'<a href="https://example.invalid/">{url}</a>',False),
        ('Trong mã script','<script>'+url+'</script>',False),
        ('Dấu câu cuối dòng',url+'，',True),
        ('Xuống dòng sau địa chỉ',url+'\n',True),
    ]
    for cls in (Links,Trial):
        bad=[]
        for name,s,expected in tests:
            parser=cls()
            parser.feed(s)
            parser.close()
            if parser.values!=({url} if expected else set()):bad.append(name)
        print(cls.__name__,len(tests)-len(bad),'/',len(tests),bad)
        if cls is Trial:assert not bad

if __name__=='__main__':
    run()
