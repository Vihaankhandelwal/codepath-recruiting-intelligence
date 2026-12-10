const { chromium } = require('playwright-core')   // npm i playwright-core; run from website_code/: node tools/clicktest.js;
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage();
 const fs=require('fs');
 for (const f of fs.readdirSync('previews').filter(f=>f.endsWith('.html'))){
  await p.goto('file://'+process.cwd()+'/previews/'+f);
  const n=await p.locator('details').count();
  let opened=0;
  for(let i=1;i<n;i++){ await p.locator('summary').nth(i).click(); if(await p.locator('details').nth(i).evaluate(e=>e.open)) opened++; }
  await p.locator('summary').nth(0).click(); const closed=!(await p.locator('details').nth(0).evaluate(e=>e.open));
  const ld=await p.locator('script[type="application/ld+json"]').count();
  console.log(f, `faq=${n} opened_on_click=${opened}/${n-1} first_closes=${closed} jsonld=${ld}`);
 }
 await b.close();
})();
