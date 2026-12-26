"""Build separate offline review pages from the pinned legal drafts.
Never writes to repository root, dist, or a deployment destination.
"""
import argparse
import hashlib
import importlib.util
import json
from html import escape
from pathlib import Path

LAB=Path(__file__).resolve().parent
ROOT=LAB.parents[1]
SOURCES=(
 ("privacy.html","개인정보처리방침","docs/privacy-policy-release-draft-ko.md","4c49d859c11dae5c7b5e25ea217d11c1b59f0026"),
 ("terms.html","이용약관","docs/terms-of-service-draft-ko.md","4c93b7f2eb1e8af8e907fa799d5721d3646a0dfc"),
)
PIN="db66f2d2285e7267929aeeac5107b771cb609582"
V2_SOURCES=(
 ("privacy.html","개인정보처리방침","docs/privacy-policy-review-v2-ko.md","945f38be9f9feb5780af3d9c2ea66a6b49516ec8"),
 ("terms.html","이용약관","docs/terms-of-service-review-v2-ko.md","d2c34c0319989f03b558e4957452d28ea13cf547"),
)
V2_PINS={
 "privacy.html":"76995d0f501c238bb8de10fb9949d84e1e7526bd",
 "terms.html":"90031406415430b768bc5d0f7c7c05d4907a84ef",
}

V3_SOURCES=(("privacy.html","개인정보처리방침","docs/privacy-policy-review-v3-ko.md","ee298edf89891c03d0f57fe2e30e16ecac05ece4"),V2_SOURCES[1])
V3_PINS={"privacy.html":"1deaf1464f734486765769b62b5d8249796cdd6f","terms.html":V2_PINS["terms.html"]}

def git_blob(raw):
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()

def build(source,output,revision='v1'):
    if revision not in ('v1','v2','v3'):
        raise ValueError('Unknown review revision')
    source=Path(source).resolve()
    output=Path(output).resolve()
    if output.parent!=LAB or output.name!="policy-pages-review":
        raise ValueError("Only the isolated review output directory is allowed")
    if output.exists():
        raise FileExistsError("Review output already exists")
    renderer=source/"tests/legal-preview/render_preview.py"
    if git_blob(renderer.read_bytes())!="91105903cd819c5b179367ab97d6d7a541c9d33d":
        raise ValueError("Unexpected renderer revision")
    spec=importlib.util.spec_from_file_location("pinned_renderer",renderer)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pages={}
    manifest={"status":"review-only-not-approved","revision":revision,"rendererCommit":PIN,"documents":{}}
    for name,title,relative,blob in ({'v1':SOURCES,'v2':V2_SOURCES,'v3':V3_SOURCES}[revision]):
        raw=(source/relative).read_bytes()
        if git_blob(raw)!=blob:
            raise ValueError("Source draft changed: "+relative)
        digest=hashlib.sha256(raw).hexdigest()
        manifest["documents"][name]={"source":relative,"sha256":digest,"gitBlob":blob,"sourceCommit":V3_PINS[name] if revision=="v3" else V2_PINS[name] if revision=="v2" else PIN}
        other="terms.html" if name=="privacy.html" else "privacy.html"
        other_title="이용약관" if name=="privacy.html" else "개인정보처리방침"
        body=module.render_markdown(raw.decode("utf-8"),name.split(".")[0])
        pages[name]=f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>OPPORTUNE | {escape(title)} 검토용</title><style>{module.CSS}</style></head>
<body><header><div class="head"><span class="brand">OPPORTUNE</span><p>정식 게시 전 검토용</p></div></header><main>
<aside class="notice"><strong>검토용 초안 · 정식 정책 아님</strong><p>아직 시행하지 않습니다. 이 문서는 가입 또는 동의를 처리하지 않습니다. 시험용 동의 기록과도 연결되지 않습니다.</p></aside>
<nav aria-label="문서 이동"><a href="../signup-preview.html">가입 미리보기로 돌아가기</a><a href="{other}">{other_title}</a></nav>
<article>{body}<p class="source">검토 원문 SHA-256: {digest}</p></article>
<footer>OPPORTUNE · 격리 검토 전용</footer></main></body></html>"""
    output.mkdir()
    for name,html in pages.items():
        (output/name).write_text(html,encoding="utf-8")
    (output/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    return manifest

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--revision",choices=("v1","v2","v3"),default="v1")
    args=parser.parse_args()
    print(json.dumps(build(args.source,LAB/"policy-pages-review",args.revision),ensure_ascii=False))
