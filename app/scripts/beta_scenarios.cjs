const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try{
    async function login(username){
      const page=await browser.newPage();
      await page.goto(process.env.GAZE_TEST_BASE_URL+'/login/');
      await page.locator('[name=username]').fill(username);
      await page.locator('[name=password]').fill('Classroom!Test42');
      await page.getByRole('button',{name:'Sign in',exact:true}).click();
      await page.waitForURL(process.env.GAZE_TEST_BASE_URL+'/');
      return page;
    }
    const student=await login('student'),teacher=await login('teacher');
    await student.evaluate(()=>window.pageMarker=42);
    await teacher.goto(process.env.GAZE_TEST_BASE_URL+'/subject/1/');
    await teacher.locator('[name=title]').fill('Beta classroom invitation');
    await teacher.locator('[name=scheduled_at]').fill('2030-11-01T11:00');
    await teacher.getByRole('button',{name:'Schedule class'}).click();
    await student.locator('.class-card').filter({hasText:'Beta classroom invitation'}).waitFor();
    assert.equal(await student.evaluate(()=>window.pageMarker),42);
    assert.equal(await student.locator('.notification').count(),0);
    console.log('PASS teacher schedules, student sees class without reloading');
    await teacher.getByRole('link',{name:'Rename subject'}).click();
    await teacher.locator('[name=name]').fill('Updated Python');
    await teacher.getByText('Save changes').click();
    const card=(page,name)=>page.locator('.class-card').filter({hasText:name});
    await card(teacher,'Beta classroom invitation').getByText('Edit class').click();
    assert.equal(await teacher.locator('[name=scheduled_at]').inputValue(),'2030-11-01T11:00');
    await teacher.locator('[name=title]').fill('Corrected class');
    await teacher.locator('[name=scheduled_at]').fill('2030-11-01T12:30');
    await teacher.getByText('Save changes').click();
    const edited=card(student,'Corrected class');
    await edited.waitFor();
    assert.match(await edited.innerText(),/Updated Python/i);
    assert.match(await edited.innerText(),/12:30/);
    teacher.on('dialog',d=>d.accept());
    await card(teacher,'Corrected class').getByText('Cancel class').click();
    await edited.waitFor({state:'detached'});
    assert.equal(await student.evaluate(()=>window.pageMarker),42);
    console.log('PASS rename, edit time and title, cancellation, automatic dashboard updates');
    const response=await student.goto(process.env.GAZE_TEST_BASE_URL+'/reports/1/');
    assert.equal(response.status(),403);
    console.log('PASS student attendance report access denied');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
