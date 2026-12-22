const {test} = require("node:test");
const assert = require("node:assert/strict");
const {matches,compare} = require("../site/notes.js");
const a={id:"a",mode:"finance",tags:["AOCI","銀行監理"],search:"Ｂａｓｅｌ III 資本緩衝 未實現損益",created:1,updated:3};
const b={id:"b",mode:"general",tags:["AI"],search:"一般知識",created:2,updated:2};
test("case, width, Chinese substring and all terms",()=>{
  assert.equal(matches(a,{query:"basel 未實現",mode:"",tag:""}),true);
  assert.equal(matches(a,{query:"basel 不存在",mode:"",tag:""}),false);
});
test("mode and exact tag intersect with query",()=>{
  assert.equal(matches(a,{query:"資本",mode:"finance",tag:"AOCI"}),true);
  assert.equal(matches(a,{query:"資本",mode:"general",tag:"AOCI"}),false);
  assert.equal(matches(a,{query:"資本",mode:"finance",tag:"AOC"}),false);
  assert.equal(matches(b,{query:"",mode:"",tag:""}),true);
});
test("three date orders and deterministic ties",()=>{
  assert.deepEqual([a,b].sort((x,y)=>compare(x,y,"created-desc")).map(x=>x.id),["b","a"]);
  assert.deepEqual([a,b].sort((x,y)=>compare(x,y,"created-asc")).map(x=>x.id),["a","b"]);
  assert.deepEqual([a,b].sort((x,y)=>compare(x,y,"updated-desc")).map(x=>x.id),["a","b"]);
  assert.equal(compare(a,{...a,id:"b"},"updated-desc"),-1);
});

test("reflection copy is plain text and retains question order", () => {
    const {composeReflection} = require("../site/notes-reader.js");
    assert.equal(composeReflection(["問題一","問題二"],["答案一 <script>", " 答案二 "]), "問題一\n答案一 <script>\n\n問題二\n答案二");
    assert.equal(composeReflection(["問題"],[]), "問題\n");
});
