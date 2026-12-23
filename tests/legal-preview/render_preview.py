"""Generate a local review-only HTML file from the two exact Markdown drafts.
No network, login, consent form, analytics, or deployment integration.
"""
from pathlib import Path
from html import escape
import argparse
import hashlib

ROOT=Path(__file__).resolve().parents[2]
SOURCES=(
    ("terms","이용약관","docs/terms-of-service-draft-ko.md"),
    ("privacy","개인정보처리방침","docs/privacy-policy-release-draft-ko.md"),
)
CSS="""
*{box-sizing:border-box}
:root{color-scheme:light;--green:#204c3b;--line:#dce5df;--muted:#52675b}
body{margin:0;background:#f6f8f6;color:#20332b;font:16px/1.75 Pretendard,system-ui,sans-serif;overflow-wrap:anywhere}
header{background:#fff;border-bottom:1px solid var(--line)}
.head,main{max-width:960px;margin:auto;padding:20px 24px}
.brand{font-size:26px;font-weight:850;color:var(--green);letter-spacing:-1.5px}
nav{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}
nav a{display:inline-block;padding:10px 16px;border:1px solid var(--line);border-radius:10px;background:white}
a{color:#245e48}a:focus-visible{outline:3px solid #47866b;outline-offset:3px}
.notice{padding:16px 20px;background:#fff4d8;border:1px solid #d9bd76;border-radius:12px;color:#604800}
article{background:white;border:1px solid var(--line);border-radius:16px;padding:clamp(16px,4vw,36px);margin:22px 0}
h1{font-size:clamp(24px,4vw,34px);line-height:1.3;margin:8px 0 20px;letter-spacing:-.6px}
h2{font-size:21px;margin:30px 0 10px;line-height:1.45}
p{margin:10px 0;white-space:pre-wrap}
blockquote{margin:12px 0;padding:12px 16px;border-left:4px solid #8baa97;background:#eef4ef}
.table-scroll{max-width:100%;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;vertical-align:top;border:1px solid var(--line);padding:10px;min-width:100px}
th{background:#e5efe8}small,footer{color:var(--muted)}footer{padding:20px 0}
.source{font:12px/1.6 system-ui,sans-serif;color:var(--muted);overflow-wrap:anywhere}
@media(max-width:650px){.head,main{padding:16px}nav a{flex:1;text-align:center}}
@media print{body{background:white}article{border:0;padding:0}nav{display:none}.notice{border:1px solid #555}h2{break-after:avoid}}
"""

def cells(line):
    return [v.strip() for v in line.strip().strip("|").split("|")]

def render_markdown(source, prefix):
    # Deliberately limited Markdown subset used by the current drafts.
    # All input is escaped; links remain visible plain text for offline review.
    lines=source.splitlines()
    parts=[]
    i=0
    section=0
    while i<len(lines):
        line=lines[i]
        if not line.strip():
            i+=1
            continue
        if line.startswith("# "):
            parts.append("<h1>"+escape(line[2:])+"</h1>")
        elif line.startswith("## "):
            section+=1
            parts.append(f'<h2 id="{prefix}-section-{section}">'+escape(line[3:])+"</h2>")
        elif line.startswith("> "):
            parts.append("<blockquote>"+escape(line[2:])+"</blockquote>")
        elif line.startswith("|") and i+1<len(lines) and lines[i+1].startswith("|"):
            heads=cells(line)
            divider=cells(lines[i+1])
            if len(heads)!=len(divider) or not all(set(v)<=set("-: ") and "-" in v for v in divider):
                raise ValueError("unsupported table separator")
            parts.append('<div class="table-scroll" tabindex="0" role="region" aria-label="개인정보 처리 항목 표"><table><thead><tr>'+''.join('<th scope="col">'+escape(v)+'</th>' for v in heads)+'</tr></thead><tbody>')
            i+=2
            while i<len(lines) and lines[i].startswith("|"):
                row=cells(lines[i])
                if len(row)!=len(heads):
                    raise ValueError("unsupported table shape")
                parts.append("<tr>"+''.join("<td>"+escape(v)+"</td>" for v in row)+"</tr>")
                i+=1
            parts.append("</tbody></table></div>")
            continue
        else:
            parts.append("<p>"+escape(line)+"</p>")
        i+=1
    return "\n".join(parts)

def render(root=ROOT):
    articles=[]
    for key,title,relative in SOURCES:
        raw=(root/relative).read_bytes()
        source=raw.decode("utf-8")
        digest=hashlib.sha256(raw).hexdigest()
        articles.append(f'<article id="{key}" aria-label="{title}">'+
            render_markdown(source,key)+
            '<p class="source">검토 원문: '+escape(relative)+
            '<br>원문 SHA-256: '+digest+'</p></article>')
    return """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>OPPORTUNE | 법률 문서 검토용 미리보기</title>
<style>"""+CSS+"""</style></head><body>
<header><div class="head"><span class="brand">OPPORTUNE</span><p>법률 문서 검토용 미리보기</p></div></header>
<main><aside class="notice" aria-label="초안 안내"><strong>출시 전 검토용 초안 · 정식 게시 아님</strong>
<p>시행일 및 법적 요건 미확정. 동의나 가입을 처리하지 않습니다. 아래 내용은 현재 저장된 초안을 그대로 표시하며, 원문 링크는 검토용 텍스트입니다.</p></aside>
<nav aria-label="문서 이동"><a href="#terms">이용약관</a><a href="#privacy">개인정보처리방침</a></nav>
"""+ "\n".join(articles)+"""<footer>OPPORTUNE · 로컬 검토 전용 · 운영 서비스와 연결되지 않음</footer></main></body></html>"""

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    if args.output.suffix.lower()!=".html":
        parser.error("HTML output required")
    # Explicit new output only. Do not replace existing files.
    with args.output.open("x",encoding="utf-8") as out:
        out.write(render())

if __name__=="__main__":
    main()
