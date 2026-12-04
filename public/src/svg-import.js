// Keep validation aligned with backend/svg_input.py. No scripts or network references.
export function stripDoctype(text){
 if(/<!ENTITY/i.test(text))throw Error('不支持 SVG 实体声明，请先展开实体。');
 text=text.replace(/<!DOCTYPE\s+svg(?:\s+(?:PUBLIC\s+"[^"<>\[\]]*"\s+"[^"<>\[\]]*"|SYSTEM\s+"[^"<>\[\]]*"))?\s*>/gi,'');
 if(/<!DOCTYPE/i.test(text))throw Error('不支持包含内部 DTD 的 SVG，请先展开实体。');
 return text;
}
export function sanitizeSVG(text){
 if(text.length>2_000_000)throw Error('SVG 超过 2 MB，请先简化。');
 const doc=new DOMParser().parseFromString(stripDoctype(text),'image/svg+xml');
 if(doc.querySelector('parsererror')||doc.documentElement.localName!=='svg')throw Error('不是有效的 SVG 文件。');
 const allowed=new Set(['svg','g','path','rect','ellipse','circle','line','polygon','polyline','defs','clipPath','linearGradient','radialGradient','stop']);
 const style=new Set(['fill','stroke','opacity','fill-opacity','stroke-opacity','stroke-width','stroke-linecap','stroke-linejoin','stroke-miterlimit','fill-rule','clip-rule','clip-path','display','visibility','color','stop-color','stop-opacity']);
 const attrs=new Set([...style,'d','x','y','width','height','rx','ry','r','cx','cy','x1','x2','y1','y2','points','transform','viewBox','preserveAspectRatio','id','version','style','space','gradientUnits','gradientTransform','spreadMethod','fx','fy','fr','offset','clipPathUnits']);
 const reference=/^url\(\s*['"]?#[\w.:-]+['"]?\s*\)$/i;
 function value(k,v){if(/url\(/i.test(v)&&(!['fill','stroke','clip-path'].includes(k)||!reference.test(v)))throw Error('SVG 只支持本文件内的渐变或裁剪引用。');if(/@import|expression\(|javascript:/i.test(v))throw Error('请移除 SVG 脚本和外部引用。');}
 doc.querySelectorAll('metadata,title,desc').forEach(n=>n.remove());
 for(const n of doc.querySelectorAll('*')){
  if(!allowed.has(n.localName)||(n.namespaceURI&&n.namespaceURI!=='http://www.w3.org/2000/svg'))throw Error(`暂不支持 ${n.localName}。请先将文字、滤镜、蒙版或外部引用展开为路径。`);
  for(const a of [...n.attributes]){
   const k=a.localName;
   if(a.namespaceURI==='http://www.w3.org/2000/xmlns/')continue;
   if(/^(aria-|data-)/.test(k)||['class','role','focusable','enable-background'].includes(k)){n.removeAttributeNode(a);continue;}
   if(!attrs.has(k)||/^on/i.test(k))throw Error(`暂不支持 SVG 属性 ${k}。`);
   if(k==='style'){
    const declarations=[];
    for(const item of a.value.split(';')){const i=item.indexOf(':');if(i<0)continue;const key=item.slice(0,i).trim(),v=item.slice(i+1).trim();if(key==='enable-background')continue;if(!style.has(key))throw Error(`暂不支持 SVG 样式 ${key}。`);value(key,v);declarations.push(key+':'+v);}
    n.setAttribute('style',declarations.join(';'));
   }else value(k,a.value);
  }
 }
 return new XMLSerializer().serializeToString(doc.documentElement);
}
