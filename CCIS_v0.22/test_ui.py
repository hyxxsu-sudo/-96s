import subprocess, sys, time, tempfile, pathlib, os
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as tmp:
 os.environ['CCIS_DB']=str(pathlib.Path(tmp)/'startup.db')
 import app
 app.DB=pathlib.Path(tmp)/'test.db';app.init();app.put('config',app.DEFAULT);app.put('dataset',app.generate());salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 import threading, uvicorn
 server=uvicorn.Server(uvicorn.Config(app.app,host='127.0.0.1',port=18765,log_level='error'))
 th=threading.Thread(target=server.run,daemon=True);th.start()
 try:
  for _ in range(100):
   if server.started:break
   time.sleep(.1)
  with sync_playwright() as p:
   browser=getattr(p,os.environ.get('CCIS_BROWSER','chromium')).launch(executable_path=os.environ.get('CCIS_CHROMIUM'));page=browser.new_page(viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   
   page.goto('http://127.0.0.1:18765');page.locator('#pw').fill('test');page.locator('#pw').press('Enter');page.get_by_role('heading',name='기업신용 현황').wait_for();page.locator('aside button').nth(1).click();page.locator('.companylink').first.wait_for();assert page.locator('.companylink').count()==25
   page.locator('#search').fill('C001');page.wait_for_function("document.querySelectorAll('.companylink').length===1");page.locator('.companylink').click();page.get_by_text('업종 실측 참고 비교').wait_for();page.get_by_role('button',name='목록',exact=True).click();page.locator('#search').wait_for();assert page.locator('#search').input_value()=='C001';page.locator('#search').fill('NO_MATCH_123');page.get_by_text('검색 조건에 맞는 기업이 없습니다.').wait_for();page.get_by_role('button',name='업종 데이터 품질',exact=True).click();page.get_by_role('heading',name='업종 데이터 품질').wait_for()
   page.get_by_role('button',name='DART 공시',exact=True).click();page.get_by_text('삼성전자',exact=False).first.wait_for()
   page.get_by_role('button',name='관측 시점 복원',exact=True).click();page.get_by_role('button',name='복원',exact=True).click();page.locator('details').first.wait_for()
   page.get_by_role('button',name='로그아웃',exact=True).click();page.locator('#pw').wait_for();assert not errors,errors
   browser.close();print('PASS:',os.environ.get('CCIS_BROWSER','chromium'),'login, navigation, pagination, search, detail, benchmark, back, quality, DART, observation replay, logout')
 finally:server.should_exit=True;th.join(5)
