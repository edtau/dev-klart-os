// Dependency-free whitepaper generator, A4. Source data lives in docs/chapters.json.
function render(chapters) {
  const sources=[
    ["Debian 13", "https://www.debian.org/releases/trixie/"],
    ["Debian Live", "https://www.debian.org/CD/live/"],
    ["Debian Installer", "https://live-team.pages.debian.net/live-manual/html/live-manual/customizing-installer.en.html"],
    ["live-build", "https://manpages.debian.org/trixie/live-build/lb_config.1.en.html"],
    ["labwc", "https://manpages.debian.org/trixie/labwc/labwc-actions.5.en.html"],
    ["labwc-konfiguration", "https://manpages.debian.org/trixie/labwc/labwc-config.5.en.html"],
    ["Fuzzel", "https://manpages.debian.org/trixie/fuzzel/fuzzel.1.en.html"]
  ];
  const navy='113449',teal='076779',paper='F3F6F4',white='FFFFFF',ink='193746',muted='496573',red='F06743',pale='D6E8ED';
  let md='# KLART OS\n\n**Whitepaper · 0.3 · 19 december 2026**  \nDebian 13 (trixie) · amd64 · Utvecklingsversion\n\n', streams=[], content='';
  const rgb=color=>color.match(/../g).map(x=>(parseInt(x,16)/255).toFixed(3)).join(' ');
  function box(x,y,w,h,c){content+=rgb(c)+' rg '+x+' '+(842-y-h)+' '+w+' '+h+' re f\n'}
  function width(s,z,b=false){
    return [...s].reduce((n,c)=>n+(c===' '?0.28:/[.,:;ilI'!|]/.test(c)?0.27:/[fjrt()]/.test(c)?.36:/[mwMW@%]/.test(c)?.91:/[A-ZÅÄÖ]/.test(c)?.73:.57),0)*z*(b?1.06:1)
  }
  function text(x,y,s,z=11,col=ink,b=false){
    const t=s.replaceAll('–','-').replaceAll('…','...').replace(/[\\()]/g,m=>'\\'+m);
    if(/[^\x20-\xff]/.test(t))throw Error(t);
    if(x+width(t,z,b)>592||y>837)throw Error('Overflow '+t);
    content+='BT /'+(b?'B':'R')+' '+z+' Tf '+rgb(col)+' rg '+x+' '+(842-y)+' Td ('+t+') Tj ET\n';
  }
  function para(x,y,s,z,max,step,color,b=false){
    let line='';
    for(const word of s.split(' ')){
      if(line&&width(line+' '+word,z,b)>max){text(x,y,line,z,color,b);line='';y+=step}
      line+=(line?' ':'')+word;
    }
    text(x,y,line,z,color,b);
    return y+step;
  }
  function footer(n){
    box(44,794,507,1,'B8CBD0');text(44,814,'KLART OS     /     WHITEPAPER      0.3',9,muted,true);
    text(487,814,String(n).padStart(2,'0')+'   /   12',9,muted,true);
    streams.push(content);content='';
  }
  function desk(y,variant) {
    box(44,y,507,184,'C4DAE4');
    box(44,y+109,507,75,'769DAF');box(44,y+130,507,54,'507C91');
    const cx=481,cy=842-y-47;
    content+=rgb(red)+' rg '+cx+' '+(cy+20)+' m '+(cx+27)+' '+(cy+20)+' '+(cx+27)+' '+(cy-20)+' '+cx+' '+(cy-20)+' c '+(cx-27)+' '+(cy-20)+' '+(cx-27)+' '+(cy+20)+' '+cx+' '+(cy+20)+' c f\n';
    const panel=(x,t,w,h,top,lines,night=false)=>{
      box(x,y+t,w,h,night?navy:white);box(x,y+t,w,16,night?teal:navy);
      text(x+7,y+t+11,top,8.2,white,true);text(x+w-30,y+t+11,'-    +    x',7,white);
      lines.forEach((s,i)=>text(x+8,y+t+29+i*12,s,8.3,night?white:ink))
    };
    if(variant==='workspace'){
      // Focus mode: pictures of the other windows in a column, one program in front.
      panel(56,12,92,50,'Dokument',['Ekonomi','Manus']);
      panel(56,70,92,50,'Webb',['Nyheter']);
      panel(56,128,92,46,'Anteckningar',['Att göra'],true);
      panel(162,12,373,162,'Terminal',['~/Projekt/dev-klart-os  $  git status --short',' M  docs/WHITEPAPER.md','','~/Projekt/dev-klart-os  $  _'],true);
    }else if(variant==='menu'){
      panel(62,10,140,164,'KLART OS',['Sök ...','Utforskaren','Terminal','Anteckningar','Snabbanteckning','Inställningar','Nätverk','Ljud','Lås','Logga ut','Ström ...']);
      panel(222,60,238,88,'Sök     wifi',['Inställningar   /   Wi-Fi','Inställningar   /   Nätverk','','Enter   Öppna          Esc   Avbryt']);
    }else{
      panel(65,24,186,123,'Utforskaren',['Dokument      Projekt      Inställningar','','Mina projekt','Resplan.odt','Utkast.txt','Läslista.txt']);
      panel(217,85,214,78,'Sök     ter',['Terminal','Program   /   Terminal','Fil   /   terminal.txt'],true)
    }
  }
  box(0,0,595,842,navy);box(44,59,32,5,red);
  text(44,98,'SYSTEMDESIGN     /     WHITEPAPER     0.3',10,pale,true);
  text(40,209,'KLART OS',75,white,true);
  text(44,260,'Ett Linuxskrivbord för koncentrerat arbete',19,white);
  text(44,303,'Från första tangenttryck till installerad dator',13,pale);
  desk(382,'cover');
  text(44,634,'DEBIAN 13     /     AMD64     /     WAYLAND     /     LABWC',11,white,true);
  text(44,679,'Design, teknik, provning och leveransplan',13,pale);
  text(44,762,'19 december 2026',10,pale);text(381,762,'UTVECKLINGSVERSION',10,pale,true);
  streams.push(content);content='';
  chapters.forEach(([tag,title,lead,h1,a,h2,b,grid,h3,c],i)=>{
    const no=String(i+1).padStart(2,'0');
    md+='## '+(i+1)+'. '+title+'\n\n**'+lead+'**\n\n### '+h1+'\n\n'+a+'\n\n### '+h2+'\n\n'+b+'\n\n';
    box(0,0,595,8,teal);box(44,46,22,4,red);text(77,51,no+'    /    '+tag.toUpperCase(),10,teal,true);
    let z=26;while(width(title,z,true)>505)z--;
    text(44,98,title,z,navy,true);
    let y=para(44,134,lead,13.3,502,19,teal,true)+18;
    const block=(h,p)=>{
      text(44,y,h,14,navy,true);y+=24;
      y=para(44,y,p,12.2,500,17.8,ink)+19;
    };
    block(h1,a);block(h2,b);
    if(typeof grid==='string'){
      desk(y-5,grid);y+=194;
      let caption=grid==='menu'?'Systemmeny och sök med diagnostik utanför huvudmenyn.':'Fokusläget: ett program framme, de andra som bilder i kolumnen.';
      text(44,y,caption+'   /   Designskiss',9,muted);
      y+=29;md+='*'+caption+' Se designskissen i PDF-versionen.*\n\n';
    }else{
      grid.forEach(([left,right],idx)=>{
        const lh=width(left,10,true)>146||width(right,10,idx===0)>321?42:31;
        box(44,y-6,507,lh,idx===0?navy:idx%2?paper:'E5EEF0');
        para(54,y+11,left,10,146,12.5,idx?ink:white,true);
        para(217,y+11,right,10,321,12.5,idx?ink:white,idx===0);
        y+=lh;md+='| '+left+' | '+right+' |\n'+(idx===0?'|---|---|\n':'');
      });
      y+=20;md+='\n';
    }
    block(h3,c);
    if(y>818)throw Error('Page overflow '+i+' '+y);
    md+='### '+h3+'\n\n'+c+'\n\n';footer(i+2)
  });
  box(0,0,595,8,teal);text(44,58,'11    /    REFERENSER',10,teal,true);text(44,105,'Tekniska källor',26,navy,true);
  let sourcesY=159;md+='## 11. Tekniska källor\n\n';
  for(let [title,url] of sources){
    md+='- ['+title+']('+url+')\n';
    text(44,sourcesY,title,12,ink,true);text(44,sourcesY+19,url,8.3,teal);
    sourcesY+=63;
  }
  box(44,629,507,111,paper);
  text(58,654,'Projekt och testunderlag',13,navy,true);
  text(58,679,'https://github.com/edtau/dev-klart-os',11,teal);
  text(58,707,'Se CHECKLIST.md och docs/TESTPROTOKOLL.md för nästa verifiering.',10,ink);
  footer(12);
  const objects=['','<< /Type /Catalog /Pages 2 0 R >>','',
   '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
   '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'];
  const kids=[];
  for(const s of streams){
    let id=objects.length;kids.push(id+' 0 R');
    objects.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /R 3 0 R /B 4 0 R >> >> /Contents '+(id+1)+' 0 R >>');
    objects.push('<< /Length '+s.length+' >>\nstream\n'+s+'endstream');
  }
  objects[2]='<< /Type /Pages /Count '+kids.length+' /Kids ['+kids.join(' ')+'] >>';
  let pdf='%PDF-1.4\n%\xe2\xe3\xcf\xd3\n', offsets=[];
  for(let i=1;i<objects.length;i++){offsets.push(pdf.length);pdf+=i+' 0 obj\n'+objects[i]+'\nendobj\n'}
  const xref=pdf.length;
  pdf+='xref\n0 '+objects.length+'\n0000000000 65535 f \n'+offsets.map(o=>String(o).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size '+objects.length+' /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF\n';
  if(kids.length!==12||offsets.some((o,i)=>!pdf.startsWith((i+1)+' 0 obj',o)))throw Error('Broken xref');
  return {pdf,md};
}
if(typeof module!=='undefined'){
  const fs=require('node:fs');
  const {pdf,md}=render(require('../docs/chapters.json'));
  for(const [path,data,encoding] of [['docs/WHITEPAPER.md',md,'utf8'],['docs/KLART_OS_Whitepaper.pdf',pdf,'latin1']]){
    if(process.argv.includes('--check')){
      if(fs.readFileSync(path,encoding)!==data)throw Error('Regenerate '+path);
    }else fs.writeFileSync(path,data,encoding);
  }
}
