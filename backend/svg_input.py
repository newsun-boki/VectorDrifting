"""Validate inert SVG input without rejecting harmless exporter metadata."""
import re
import xml.etree.ElementTree as ET

SVG_NS = 'http://www.w3.org/2000/svg'
SHAPES = {'path','rect','circle','ellipse','polygon','polyline','line'}
STYLE = {'fill','stroke','opacity','fill-opacity','stroke-opacity','stroke-width',
         'stroke-linecap','stroke-linejoin','stroke-miterlimit','fill-rule',
         'clip-rule','clip-path','display','visibility','color','stop-color','stop-opacity'}
ATTRS = STYLE | {'d','x','y','width','height','rx','ry','r','cx','cy','x1','x2','y1','y2',
                'points','transform','viewBox','preserveAspectRatio','id','version','style','space',
                'gradientUnits','gradientTransform','spreadMethod','fx','fy','fr','offset','clipPathUnits'}
ALLOWED = SHAPES | {'svg','g','defs','clipPath','linearGradient','radialGradient','stop','title','desc'}
REFERENCE = re.compile(r'url\(\s*[\'"]?#([\w.:-]+)[\'"]?\s*\)', re.I)

def strip_doctype(text):
    # A legacy external declaration is inert after removal; internal subsets and
    # entity declarations remain forbidden and are never handed to an XML parser.
    if re.search(r'<!ENTITY', text, re.I):
        raise ValueError('不支持 SVG 实体声明，请先展开实体。')
    text = re.sub(r'<!DOCTYPE\s+svg(?:\s+(?:PUBLIC\s+"[^"<>\[\]]*"\s+"[^"<>\[\]]*"|SYSTEM\s+"[^"<>\[\]]*"))?\s*>', '', text, flags=re.I)
    if re.search(r'<!DOCTYPE', text, re.I):
        raise ValueError('不支持包含内部 DTD 的 SVG，请先展开实体。')
    return text

def declarations(el):
    result = {}
    for item in el.get('style','').split(';'):
        if ':' not in item: continue
        k,v = map(str.strip,item.split(':',1))
        if k=='enable-background': continue
        if k not in STYLE: raise ValueError('暂不支持 SVG 样式 '+k+'。')
        result[k]=v
    return result

def reference(value):
    match=REFERENCE.fullmatch(value.strip())
    if not match: raise ValueError('SVG 只支持本文件内的渐变或裁剪引用。')
    return match[1]

def validated_root(text):
    try: root=ET.fromstring(strip_doctype(text))
    except ET.ParseError as exc: raise ValueError('不是有效的 SVG 文件：'+str(exc)) from exc
    if root.tag.split('}')[-1]!='svg': raise ValueError('请选择有效的 SVG 文件。')
    def check(el,depth=0):
        if depth>30: raise ValueError('SVG 分组层级过深。')
        tag=el.tag.split('}')[-1]
        if tag not in ALLOWED or (el.tag.startswith('{') and not el.tag.startswith('{'+SVG_NS+'}')):
            raise ValueError('暂不支持 '+tag+'；请先将文字、滤镜、蒙版或外部引用展开为路径。')
        for key,value in list(el.attrib.items()):
            name=key.split('}')[-1]
            if name.startswith(('aria-','data-')) or name in {'class','role','focusable','enable-background'}:
                del el.attrib[key];continue
            if name not in ATTRS or name.lower().startswith('on'):
                raise ValueError('暂不支持 SVG 属性 '+name+'。')
            if re.search(r'@import|expression\(|javascript:',value,re.I):
                raise ValueError('SVG 不支持脚本或外部引用。')
        own=declarations(el)
        if 'style' in el.attrib: el.set('style',';'.join(k+':'+v for k,v in own.items()))
        for key,value in {**el.attrib,**own}.items():
            if re.search(r'url\(',value,re.I):
                if key not in {'fill','stroke','clip-path'}: raise ValueError('不支持此 SVG 引用属性。')
                reference(value)
        for child in list(el):
            if child.tag.split('}')[-1] in {'metadata','title','desc'}: el.remove(child)
            else: check(child,depth+1)
    check(root)
    return root
