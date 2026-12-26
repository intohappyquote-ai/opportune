"""Offline profile UI test. Real page and profile sync, synthetic auth and storage."""
import runpy
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
INDEX = runpy.run_path(str(LAB / "guest-search-privacy-test.py"))["INDEX"]
INDEX["data"][0]["등록일시"] = "2026-12-27 00:00:00"


def check(browser):
    context = browser.new_context(service_workers="block", viewport={"width":390, "height":844})
    errors = []
    page = context.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("dialog", lambda dialog: dialog.accept())

    def serve(route):
        url = urlsplit(route.request.url)
        if url.netloc != "opportune.invalid":
            return route.abort()
        if url.path == "/":
            return route.fulfill(path=ROOT / "index.html", content_type="text/html; charset=utf-8")
        if url.path == "/lite/index.json":
            return route.fulfill(json=INDEX)
        if url.path == "/web/account.mjs":
            return route.fulfill(body="export {};", content_type="text/javascript")
        if url.path.startswith("/web/") and url.path.endswith(".mjs"):
            path = (ROOT / url.path[1:]).resolve()
            if path.is_relative_to(ROOT / "web") and path.is_file():
                return route.fulfill(path=path, content_type="text/javascript")
        return route.fulfill(status=404, body="")

    context.route("**/*", serve)
    page.clock.set_fixed_time(datetime.fromisoformat("2026-12-26T23:59:00+09:00"))
    page.goto("https://opportune.invalid/")
    expect(page.locator("#homeCount")).to_contain_text("1건")
    page.evaluate("""async () => {
      const {createProfileSync}=await import('/web/account-profile.mjs');
      const send=(type,detail)=>window.dispatchEvent(new CustomEvent('opportune:'+type,{detail}));
      let row={age:21,seen_through:50}, attempt=0;
      const client={auth:{getUser:async()=>({data:{user:{id:'A'}}})},from(name){
        if(name!=='account_interests')throw Error('unexpected write');
        return {select:()=>({eq:()=>({maybeSingle:async()=>({data:row})})}),
          upsert:async payload=>{
            if(Object.keys(payload).sort().join(',')!=='seen_through,user_id'||payload.user_id!=='A')
              throw Error('unexpected profile fields');
            row={...row,...payload};
            return {};
          },
          delete:()=>({eq:async(key,id)=>{
            if(key!=='user_id'||id!=='A')throw Error('bad scope');
            if(++attempt===2)row=null;
            return {};
          }})};
      }};
      const sync=createProfileSync(client,state=>send('profile-state',state));
      window.addEventListener('opportune:profile-write',e=>sync.write(e.detail.value,e.detail.kind));
      window.addEventListener('opportune:profile-reload',()=>sync.reload());
      send('account-state',{authenticated:true,identity:'A'});
      send('saved-state',{mode:'ready',busy:false,ids:['test001']});
      await sync.connect('A');
    }""")
    page.locator('nav [data-go="profile"]').click()
    expect(page.locator("#myProfileCount")).to_have_text("1")
    page.locator("#myPrivacyPanel summary").click()
    button = page.locator("#clearProfile")
    status = page.locator("#profileDeletionStatus")
    button.click()
    expect(status).to_be_visible()
    expect(status).to_contain_text("삭제 여부를 확인하지 못했어요")
    expect(button).to_be_disabled()
    page.locator("#checkProfileAgain").click()
    expect(page.locator("#age")).to_have_value("21")
    expect(button).to_be_enabled()
    button.click()
    expect(status).to_contain_text("맞춤 조건과 확인 기준일을 삭제했어요")
    expect(page.locator("#age")).to_have_value("")
    expect(page.locator("#myProfileCount")).to_have_text("0")
    expect(page.locator("#myCloudCount")).to_have_text("1")
    expect(page.locator("#memberSettings")).to_be_visible()
    personal = page.locator('nav [data-go="personal"]')
    alert = page.locator("#newAlertStatus")
    show = page.locator("#newAlertOpen")
    mark = page.locator("#markChecked")
    personal.click()
    expect(alert).to_contain_text("기준일을 설정")
    mark.click()
    expect(alert).to_have_text("신규 공고 0건")
    expect(show).to_be_disabled()
    page.clock.set_fixed_time(datetime.fromisoformat("2026-12-27T00:01:00+09:00"))
    page.locator('nav [data-go="profile"]').click()
    personal.click()
    expect(alert).to_have_text("신규 공고 1건")
    expect(show).to_be_enabled()
    show.click()
    expect(page.locator("#results h2")).to_have_text(INDEX["data"][0]["서비스명"])
    personal.click()
    mark.click()
    expect(alert).to_have_text("신규 공고 0건")
    expect(show).to_be_disabled()
    expect(page.locator("#newSinceStatus")).to_contain_text("2026-12-27")
    print("PASS KST rollover: unset, 0, 1, open result, mark checked, 0")
    if errors:
        raise AssertionError(errors)
    context.close()
    print("PASS mobile: no-op, reload, verified deletion, saved count and member view")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            check(browser)
        finally:
            browser.close()
