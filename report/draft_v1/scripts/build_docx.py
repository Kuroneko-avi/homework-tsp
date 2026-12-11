"""Build Word draft from its authoritative Markdown; native tables, headings and footnotes."""
from pathlib import Path
import re,json,zipfile
from lxml import etree
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
ROOT=Path(__file__).resolve().parents[1]
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main';R='http://schemas.openxmlformats.org/officeDocument/2006/relationships';PR='http://schemas.openxmlformats.org/package/2006/relationships';CT='http://schemas.openxmlformats.org/package/2006/content-types'
def setfont(style,size,bold=False):
 style.font.name='Times New Roman';style.font.size=Pt(size);style.font.bold=bold;style.font.color.rgb=RGBColor(0,0,0)
 rf=style.element.get_or_add_rPr().get_or_add_rFonts();rf.set(qn('w:eastAsia'),'Noto Serif CJK SC');rf.set(qn('w:ascii'),'Times New Roman');rf.set(qn('w:hAnsi'),'Times New Roman')
 for key in ['asciiTheme','hAnsiTheme','eastAsiaTheme']:
  rf.attrib.pop(qn('w:'+key),None)

def hyperlink(p,text,url):
 rid=p.part.relate_to(url,RT.HYPERLINK,is_external=True);h=OxmlElement('w:hyperlink');h.set(qn('r:id'),rid);r=OxmlElement('w:r');pr=OxmlElement('w:rPr');color=OxmlElement('w:color');color.set(qn('w:val'),'245B8B');pr.append(color);r.append(pr);t=OxmlElement('w:t');t.text=text;r.append(t);h.append(r);p._p.append(h)

def math_run(text):
 r=OxmlElement('m:r');t=OxmlElement('m:t');t.text=text;r.append(t);return r

def math_sub(base,sub):
 s=OxmlElement('m:sSub');e=OxmlElement('m:e');e.append(math_run(base));v=OxmlElement('m:sub');v.append(sub if not isinstance(sub,str) else math_run(sub));s.extend([e,v]);return s

def display_equation(doc,source):
 p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0)
 mp=OxmlElement('m:oMathPara');m=OxmlElement('m:oMath');mp.append(m);p._p.append(mp)
 if source.startswith('$$L(\\pi)'):
  m.append(math_run('L(π) = '));summ=OxmlElement('m:nary');pr=OxmlElement('m:naryPr')
  char=OxmlElement('m:chr');char.set(qn('m:val'),'∑');pr.append(char);lim=OxmlElement('m:limLoc');lim.set(qn('m:val'),'undOvr');pr.append(lim);summ.append(pr)
  for name,text in [('sub','i = 1'),('sup','n')]:
   e=OxmlElement('m:'+name);e.append(math_run(text));summ.append(e)
  expr=OxmlElement('m:e');rad=OxmlElement('m:rad');rp=OxmlElement('m:radPr');hide=OxmlElement('m:degHide');hide.set(qn('m:val'),'1');rp.append(hide);rad.append(rp);rad.append(OxmlElement('m:deg'));root=OxmlElement('m:e')
  for j,coord in enumerate(['a','b']):
   if j:root.append(math_run(' + '))
   sq=OxmlElement('m:sSup');e=OxmlElement('m:e');e.append(math_run('('));e.append(math_sub(coord,math_sub('π','i')));e.append(math_run(' − '));e.append(math_sub(coord,math_sub('π','i + 1')));e.append(math_run(')'));sq.append(e);sup=OxmlElement('m:sup');sup.append(math_run('2'));sq.append(sup);root.append(sq)
  rad.append(root);expr.append(rad);summ.append(expr);m.append(summ)
 else:
  m.append(math_sub('L','policy'));m.append(math_run(' = −𝔼[min(rA, clip(r, 1 − ε, 1 + ε)A)]'))

def main():
 source=(ROOT/'report.md').read_text(encoding='utf-8');definitions={k:v for k,v in re.findall(r'^\[\^([^]]+)\]: (.+)$',source,re.M)}
 body=re.sub(r'^\[\^[^]]+\]: .+$','',source,flags=re.M);used=[]
 doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
 sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1);sec.header_distance=Inches(.45);sec.footer_distance=Inches(.45);sec.different_first_page_header_footer=True
 setfont(doc.styles['Normal'],12);pf=doc.styles['Normal'].paragraph_format;pf.line_spacing=1.1;pf.space_after=Pt(6);pf.first_line_indent=Pt(24);pf.widow_control=True
 for name,size in [('Title',19),('Subtitle',14),('Heading 1',15),('Heading 2',12.5),('Caption',10)]:
  setfont(doc.styles[name],size,bold=name in ['Title','Heading 1','Heading 2']);p=doc.styles[name].paragraph_format;p.first_line_indent=Pt(0);p.line_spacing=1.1;p.space_before=Pt(12 if name.startswith('Heading') else 0);p.space_after=Pt(7);p.keep_with_next=name.startswith('Heading')
 for node in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):node.set(qn('w:val'),'nil')
 for name,size in [('Footnote Text',9),('Table Body',10),('Reference',10),('Cover Info',12)]:
  st=doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH);st.base_style=doc.styles['Normal'];setfont(st,size);st.paragraph_format.first_line_indent=Pt(0);st.paragraph_format.space_after=Pt(3);st.paragraph_format.line_spacing=1.05
 doc.styles['Footnote Text'].paragraph_format.space_after=Pt(0)
 doc.styles['Footnote Text'].paragraph_format.keep_together=True
 doc.styles['Subtitle'].font.italic=False
 h=sec.header.paragraphs[0];h.text='课题六课程大作业初稿';h.paragraph_format.first_line_indent=Pt(0);h.alignment=WD_ALIGN_PARAGRAPH.RIGHT
 for r in h.runs:r.font.size=Pt(9)
 f=sec.footer.paragraphs[0];f.alignment=WD_ALIGN_PARAGRAPH.CENTER;f.paragraph_format.first_line_indent=Pt(0)
 field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');f._p.append(field)
 def rich(p,text):
  pattern=r'(\[\^[^]]+\]|https?://[^\s；。，]+)'
  for chunk in re.split(pattern,text):
   if chunk.startswith('[^'):
    key=chunk[2:-1];assert key in definitions and key not in used,key;used.append(key);run=p.add_run();el=OxmlElement('w:footnoteReference');el.set(qn('w:id'),str(len(used)));run._r.append(el);run.font.superscript=True
   elif chunk.startswith('http'):hyperlink(p,chunk,chunk)
   else:p.add_run(chunk)
 lines=body.splitlines();i=0;cover=True;refs=False
 while i<len(lines):
  line=lines[i].strip()
  if not line:i+=1;continue
  if line.startswith('# '):
   p=doc.add_paragraph(line[2:],'Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_before=Pt(76);p.paragraph_format.space_after=Pt(18)
  elif line.startswith('## '):
   title=line[3:]
   if cover:doc.add_page_break();cover=False
   refs=title.startswith('参考文献')
   doc.add_paragraph(title,'Heading 1')
  elif line.startswith('### '):doc.add_paragraph(line[4:],'Heading 2')
  elif line.startswith('$$'):display_equation(doc,line)
  elif re.match(r'^表\d+ ',line):
   p=doc.add_paragraph(line,'Caption');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True
  elif line.startswith('!['):
   match=re.match(r'!\[(.*?)\]\((.*?)\)',line);caption,path=match.groups()
   p=doc.add_paragraph();p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.keep_with_next=True;p.alignment=WD_ALIGN_PARAGRAPH.CENTER
   p.add_run().add_picture(str(ROOT/path),width=Inches(5.5 if 'architecture' in path else 6.35))
   cap=doc.add_paragraph(caption,'Caption');cap.alignment=WD_ALIGN_PARAGRAPH.CENTER;cap.paragraph_format.keep_with_next=False
  elif line.startswith('|'):
   rows=[]
   while i<len(lines) and lines[i].strip().startswith('|'):
    row=[x.strip() for x in lines[i].strip().strip('|').split('|')]
    if not all(re.fullmatch(r':?-+:?',x or ' ') for x in row):rows.append(row)
    i+=1
   i-=1;cols=len(rows[0]);t=doc.add_table(rows=0,cols=cols);t.autofit=False
   widths=([1.9,4.6] if cols==2 else [1.55,2.0,2.95] if cols==3 else [1.0,1.8,1.8,1.9])
   if cols==3 and '成员' in rows[0][0]:widths=[.8,1.5,4.2]
   if cols==4 and '节点数' in rows[0][0]:widths=[.7,2.0,2.0,1.8]
   for c,w in zip(t.columns,widths):c.width=Inches(w)
   tblpr=t._tbl.tblPr;borders=OxmlElement('w:tblBorders')
   for edge in ['top','left','bottom','right','insideH','insideV']:
    el=OxmlElement('w:'+edge);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');borders.append(el)
   tblpr.append(borders)
   for ridx,row in enumerate(rows):
    rr=t.add_row();trpr=rr._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
    if ridx==0:trpr.append(OxmlElement('w:tblHeader'))
    for c,(value,width) in enumerate(zip(row,widths)):
     cell=rr.cells[c];cell.width=Inches(width);tcpr=cell._tc.get_or_add_tcPr();margins=OxmlElement('w:tcMar')
     for edge in ['top','bottom','left','right']:
      v=OxmlElement('w:'+edge);v.set(qn('w:w'),'75');v.set(qn('w:type'),'dxa');margins.append(v)
     tcpr.append(margins)
     if ridx==0:sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'EAF0F5');tcpr.append(sh)
     pp=cell.paragraphs[0];pp.style='Table Body';pp.paragraph_format.keep_with_next=(ridx<len(rows)-1);rich(pp,value)
     if rows[0][0] in ['节点数','配置'] and c>0:pp.alignment=WD_ALIGN_PARAGRAPH.RIGHT
     if ridx==0:
      for r in pp.runs:r.bold=True
   doc.add_paragraph().paragraph_format.space_after=Pt(0)
  elif cover:
   p=doc.add_paragraph(line,'Subtitle' if line.startswith('神经启发') else 'Cover Info');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(22 if line.startswith('神经启发') else 16)
  else:
   p=doc.add_paragraph(style='Reference' if refs else 'Normal');rich(p,line)
   if not refs:p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
  i+=1
 doc.core_properties.title='面向限时评测的TSP求解模型';doc.core_properties.subject='课题六课程报告初稿';doc.core_properties.author='课程小组（成员待填写）';doc.core_properties.comments='Draft; verified results and pending target-platform experiments are explicitly distinguished.'
 target=ROOT/'课题六课程报告_初稿_v1.docx';doc.save(target)
 # Attach native footnotes with source hyperlinks in their own relationship part.
 with zipfile.ZipFile(target) as z:parts={x:z.read(x) for x in z.namelist()}
 notes=etree.Element(qn('w:footnotes'),nsmap={'w':W,'r':R});nrels=etree.Element('{'+PR+'}Relationships',nsmap={None:PR});rid=0
 for ident,typ in [(-1,'separator'),(0,'continuationSeparator')]:
  n=etree.SubElement(notes,qn('w:footnote'));n.set(qn('w:id'),str(ident));n.set(qn('w:type'),typ);p=etree.SubElement(n,qn('w:p'));r=etree.SubElement(p,qn('w:r'));etree.SubElement(r,qn('w:'+typ))
 for ident,key in enumerate(used,1):
  n=etree.SubElement(notes,qn('w:footnote'));n.set(qn('w:id'),str(ident));p=etree.SubElement(n,qn('w:p'));pr=etree.SubElement(p,qn('w:pPr'));st=etree.SubElement(pr,qn('w:pStyle'));st.set(qn('w:val'),'FootnoteText')
  r=etree.SubElement(p,qn('w:r'));rp=etree.SubElement(r,qn('w:rPr'));va=etree.SubElement(rp,qn('w:vertAlign'));va.set(qn('w:val'),'superscript');etree.SubElement(r,qn('w:footnoteRef'))
  for chunk in re.split(r'(https?://[^\s；。，]+)',' '+definitions[key]):
   parent=p
   if chunk.startswith('http'):
    rid+=1;rel=etree.SubElement(nrels,'{'+PR+'}Relationship');rel.set('Id',f'rId{rid}');rel.set('Type',R+'/hyperlink');rel.set('Target',chunk);rel.set('TargetMode','External');parent=etree.SubElement(p,qn('w:hyperlink'));parent.set(qn('r:id'),f'rId{rid}')
   rr=etree.SubElement(parent,qn('w:r'));tt=etree.SubElement(rr,qn('w:t'));tt.set('{http://www.w3.org/XML/1998/namespace}space','preserve');tt.text=chunk
 rels=etree.fromstring(parts['word/_rels/document.xml.rels']);nums=[int(x.get('Id')[3:]) for x in rels if x.get('Id','').startswith('rId')];r=etree.SubElement(rels,'{'+PR+'}Relationship');r.set('Id',f'rId{max(nums)+1}');r.set('Type',R+'/footnotes');r.set('Target','footnotes.xml')
 ct=etree.fromstring(parts['[Content_Types].xml']);o=etree.SubElement(ct,'{'+CT+'}Override');o.set('PartName','/word/footnotes.xml');o.set('ContentType','application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml')
 for path,el in [('word/footnotes.xml',notes),('word/_rels/footnotes.xml.rels',nrels),('word/_rels/document.xml.rels',rels),('[Content_Types].xml',ct)]:parts[path]=etree.tostring(el,xml_declaration=True,encoding='UTF-8',standalone=True)
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
  for name,data in parts.items():z.writestr(name,data)
 stats={'body_han_characters':len(re.findall(r'[\u4e00-\u9fff]',source.split('## 参考文献')[0])),'total_han_characters':len(re.findall(r'[\u4e00-\u9fff]',source)),'markdown_total_characters':len(source),'figures':len(re.findall(r'^!\[',source,re.M)),'native_footnotes':len(used),'tables':len(doc.tables),'word_count_note':'Chinese character count is explicit; Word word-count conventions can differ. Body excludes bibliography and contribution placeholders.'}
 (ROOT/'word_count.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8');print(target,stats)
if __name__=='__main__':main()
