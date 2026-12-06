const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({headless: true, args: ["--no-sandbox"]});
  const results = [];
  async function test(name, fn) { try { await fn(); results.push("PASSOU: " + name); } catch (e) { results.push("FALHOU: " + name + " | " + e.message); } }
  async function open() { const context = await browser.newContext(); const page = await context.newPage(); await page.goto("http://127.0.0.1:5173/gestao-de-frota/"); return {context, page}; }
  async function add(page, total, trip, liters) { await page.locator("input[placeholder=\"Ex.: 125000\"]").fill(String(total)); await page.locator("input[placeholder=\"450,5\"]").fill(String(trip)); await page.locator("input[placeholder=\"40,2\"]").fill(String(liters)); await page.getByRole("button", {name:"Salvar abastecimento"}).click(); await page.waitForTimeout(300); }
  await test("abastecimento e manutenção persistem após recarregar", async () => {
    const {context,page} = await open(); await add(page, 1000, 100, 10);
    assert.equal(await page.locator(".history-item").count(),1);
    const card=page.locator(".maintenance-card").first(); await card.locator("input").fill("900"); await card.getByRole("button",{name:"Salvar km"}).click(); await page.waitForTimeout(200); await page.reload();
    assert.equal(await page.locator(".history-item").count(),1); assert.equal(await page.locator(".maintenance-card").first().locator("input").inputValue(),"900");
    const d=await page.evaluate(()=>({h:JSON.parse(localStorage.getItem("carHistory")), k:localStorage.getItem("currentKm"),m:JSON.parse(localStorage.getItem("carMaintenance"))})); assert.equal(d.h[0].tripKm,100); assert.equal(d.k,"1000"); assert.equal(d.m["Óleo do motor"],900); await context.close();
  });
  await test("histórico completo com seis registros", async () => {
    const {context,page}=await open(); await page.evaluate(()=>{let h=Array.from({length:6},(_,i)=>({id:i+1,date:"x",kmTotal:1000+i,tripKm:100,liters:10})); localStorage.setItem("carHistory",JSON.stringify(h)); localStorage.setItem("currentKm","1005");}); await page.reload(); assert.equal(await page.locator(".history-item").count(),6); await context.close();
  });
  await test("dados corrompidos são preservados e botões ficam bloqueados", async () => {
    const {context,page}=await open(); await page.evaluate(()=>localStorage.setItem("carHistory","[invalido")); await page.reload(); assert.equal(await page.getByRole("alert").filter({hasText:"gravação está bloqueada"}).count(),1); assert.equal(await page.getByRole("button",{name:"Salvar abastecimento"}).isDisabled(),true); assert.equal(await page.getByRole("button",{name:"Salvar km"}).first().isDisabled(),true); assert.equal(await page.getByRole("button",{name:"Feita agora"}).first().isDisabled(),true); assert.equal(await page.evaluate(()=>localStorage.getItem("carHistory")),"[invalido"); await context.close();
  });
  await test("falha de leitura bloqueia gravações", async () => {
    const context=await browser.newContext(); await context.addInitScript(()=>{Storage.prototype.getItem=function(){throw new Error("leitura bloqueada")}}); const page=await context.newPage(); await page.goto("http://127.0.0.1:5173/gestao-de-frota/"); assert.equal(await page.getByRole("button",{name:"Salvar abastecimento"}).isDisabled(),true); assert.equal(await page.getByRole("alert").filter({hasText:"gravação está bloqueada"}).count(),1); await context.close();
  });
  await test("falha de gravação é avisada", async () => {
    const context=await browser.newContext(); await context.addInitScript(()=>{Storage.prototype.setItem=function(){throw new Error("sem espaço")}}); const page=await context.newPage(); await page.goto("http://127.0.0.1:5173/gestao-de-frota/"); await page.getByRole("status").filter({hasText:"não conseguiu salvar"}).waitFor(); await context.close();
  });
  await test("duas abas preservam registros de ambas", async () => {
    const {context,page:a}=await open(); const b=await context.newPage(); await b.goto("http://127.0.0.1:5173/gestao-de-frota/"); await add(b,1000,100,10); await add(a,1100,200,20); const h=await a.evaluate(()=>JSON.parse(localStorage.getItem("carHistory"))); assert.equal(h.length,2,"esperados 2 registros, restaram " + h.length); await context.close();
  });
  console.log(results.join("\n")); await browser.close(); if(results.some(x=>x.startsWith("FALHOU:"))) process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1});
