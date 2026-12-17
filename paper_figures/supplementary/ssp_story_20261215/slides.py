"""Populate the four slides in the supplied PowerPoint template."""
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

from paper_figures.config import ROOT

OUT = ROOT / "document/ssp_story_20261215"
TITLE = "风光发电损失与场站选址"
SLIDES = [
    (
        "气候变化与现有场站",
        "固定 2025 年装机，极端天气暴露和净损失如何变化？现有场站更常落在高损失区吗？",
        "风电暴露增加，光伏暴露减少，两者单位净损失均下降。与适宜网格相比，风电场址高损失占比更高，光伏更低。",
        "右列虚线为每兆瓦年均净损失 150 MWh。紫色和橙色百分比分别为场站网格和适宜网格达到该值的比例。",
        [
            "固定 2025 年的场站位置和装机容量，按气候情景分别计算四个模式的十年均值，再对模式等权平均。暴露天数按至少发生一种事件的时段累计，同一时段只计一次。",
            "三条情景中，风电场的年均暴露都增加，单位装机净损失均低于 2030 年代。以 SSP585 为例，暴露由 30.16 天增至 31.67 天，损失由 124.29 降至 120.33 MWh/MW/年。光伏在三条路径下暴露和损失都下降。",
            "中间柱图展示 2050 年代的绝对水平。选取 2025 年有效风光装机合计最高的六国，即中国、美国、印度、德国、西班牙、巴西。美国风电在 SSP126 下损失较高，印度在 SSP585 下较高。",
            "右列沿用候选图 d 的分箱。SSP126 下，风电高损失网格在已建场址中占 34.1%，在适宜网格中占 20.0%。光伏对应 4.0% 和 9.7%。三条情景的比较方向相同。150 是描述分布尾部的分箱边界。这里按网格等权比较损失风险，场址的综合合理性还涉及发电资源、建设成本和并网条件。"
        ]
    ),
    (
        "能源转型下的风电损失",
        "从 2030 年代到 2050 年代，风电每兆瓦净损失下降，损失占正常发电量的比例也会下降吗？",
        "SSP126 下，每兆瓦净损失下降 20%，每兆瓦发电量下降 29%，损失占比由 7.02% 升至 7.90%。",
        "图 f 对比同一气候下的扩建与固定装机。2025 年风电装机至少 1 GW 的 40 个国家中，35 个减损且少发电。",
        [
            "三条路径统一采用 dispatch-2025，按各自的气候情景和装机快照计算。左侧折线从 2030 年代到 2050 年代，表示存量与新增风电场合计的全球十年均值。",
            "SSP126 下，有效风电装机由 0.98 TW 增至 12.90 TW，年均总净损失由 127.9 增至 1,350.0 TWh。单位装机净损失下降 20.0%，单位装机发电量下降 29.1%，净损失占正常基准电量的比例从 7.02% 增至 7.90%。",
            "地图展示 2050 年代 SSP126 下各国全部风电装机的年均单位净损失。巴西为 35.9，美国为 117.8，英国为 218.2 MWh/MW/年。灰色陆地缺少有效值，深红端包含高于 200 的国家。",
            "右下图比较同一气候、同一时期的扩建布局与固定 2025 年布局。每个圆点代表 2025 年有效风电装机至少 1 GW 的一个国家，菱形是全球全部有效装机。全球每兆瓦少发 411.99 MWh、少损失 21.06 MWh。40 个国家中，35 个同时少发电和少损失，另外 5 个净损失增加。"
        ]
    ),
    (
        "能源转型下的光伏损失",
        "从 2030 年代到 2050 年代，光伏能否同时增发和减损？扩建在哪些国家兼具这两项收益？",
        "三条路径下，全球光伏每兆瓦发电量均增加、净损失均下降。SSP126 下，损失占比由 4.43% 降至 3.82%。",
        "图 f 对比同一气候下的扩建与固定装机。2025 年光伏装机至少 1 GWp 的 52 个国家中，12 个增发且减损。",
        [
            "光伏沿用 dispatch-2025。左侧折线为全部光伏装机从 2030 年代到 2050 年代的全球十年均值。光伏按峰值容量 MWp 归一。",
            "SSP126 下，全球光伏每兆瓦年均发电量从 1,925 增至 2,019 MWh，净损失从 89.26 降至 80.23 MWh。有效装机从 1.32 增至 2.58 TWp，年均总净损失从 117.5 增至 207.1 TWh。",
            "地图与风电页共用色标。2050 年代 SSP126 下，巴西为 58.6，中国为 92.0，美国为 103.3 MWh/MWp/年。灰色陆地缺少有效值。",
            "右下图在相同 SSP126 气候和 2050 年代对照固定装机。全球平均每兆瓦多发 83.94 MWh、少损失 6.78 MWh。52 个 2025 年有效装机至少 1 GWp 的国家中，12 个增发且减损，包括中国和澳大利亚。11 个减损且少发电，29 个净损失增加。菱形按全球全部有效容量计算，每个国家在计数中各占一次。"
        ]
    ),
    ("气候适应性选址", "", "", "", []),
]
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
for prefix, namespace in (("p", P), ("a", A), ("r", R)):
    ET.register_namespace(prefix, namespace)


def emu(points):
    return round(12700 * points)


def xml_text(text, size, color, bold):
    return (f'<a:r><a:rPr lang="zh-CN" sz="{round(100*size)}" b="{int(bold)}">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            '<a:latin typeface="Arial"/><a:ea typeface="微软雅黑"/></a:rPr>'
            f'<a:t>{escape(text)}</a:t></a:r>')


def box(number, name, text, rect, size=17, color="17222E", bold=False):
    x, y, w, h = (emu(p) for p in rect)
    return ET.fromstring(f'''<p:sp xmlns:p="{P}" xmlns:a="{A}"><p:nvSpPr>
        <p:cNvPr id="{number}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/>
        </p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>
        <p:txBody><a:bodyPr wrap="none" lIns="0" rIns="0" tIns="0" bIns="0" anchor="ctr">
        <a:noAutofit/></a:bodyPr><a:lstStyle/><a:p><a:pPr algn="l"><a:buNone/></a:pPr>
        {xml_text(text, size, color, bold)}</a:p></p:txBody></p:sp>''')


def slide(original, number, content):
    title, question, result, footer, _ = content
    root = ET.fromstring(original)
    tree = root.find(f"./{{{P}}}cSld/{{{P}}}spTree")
    header, *old = tree.findall(f"{{{P}}}sp")
    for shape in old:
        tree.remove(shape)
    header.find(".//{*}ext").set("cx", str(emu(855)))
    para = header.find(".//{*}p")
    para.clear()
    run = ET.SubElement(para, f"{{{A}}}r")
    ET.SubElement(run, f"{{{A}}}t").text = f"R{number}: {title}"
    if not question:
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)
    for j, (label, text) in enumerate([("Question", question), ("Result", result)]):
        y = 66 + j * 25
        tree.append(box(20+j*2, label, label, (45, y, 87, 25), 17.5, "0D3470", True))
        tree.append(box(21+j*2, label+" text", text, (136, y, 803, 25), 15.4))
    tree.append(box(24, "读图说明", footer, (39, 502, 875, 23), 11.8, "455869"))
    file = OUT / f"fig{number:02d}.png"
    with Image.open(file) as im:
        width = 890
        height = width * im.height / im.width
    assert height < 381
    tree.append(ET.fromstring(f'''<p:pic xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:nvPicPr>
        <p:cNvPr id="25" name="Fig. {number}" descr="{escape(result)}"/>
        <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>
        <p:spPr><a:xfrm><a:off x="{emu(35)}" y="{emu(120)}"/>
        <a:ext cx="{emu(width)}" cy="{emu(height)}"/></a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'''))
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def notes(paras):
    body = "".join("<a:p>"+xml_text(text, 13, "19232D", False)+"</a:p>" for text in paras)
    return f'''<p:notes xmlns:p="{P}" xmlns:a="{A}"><p:cSld><p:spTree>
        <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>
        <p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide"/><p:cNvSpPr/><p:nvPr><p:ph type="sldImg"/></p:nvPr></p:nvSpPr><p:spPr/></p:sp>
        <p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes"/><p:cNvSpPr/><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>
        <p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>{body}</p:txBody></p:sp>
        </p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>'''


def relation(i, kind, path):
    return f'<Relationship Id="rId{i}" Type="{R}/{kind}" Target="../{path}"/>'


def main():
    with ZipFile(OUT / "模板.pptx") as template:
        files = {n: template.read(n) for n in template.namelist() if not n.endswith("/")}
    types = files["[Content_Types].xml"].decode()
    if 'Extension="png"' not in types:
        types = types.replace("<Override ", '<Default Extension="png" ContentType="image/png"/><Override ', 1)
    for i, content in enumerate(SLIDES, 1):
        path = f"ppt/slides/slide{i}.xml"
        files[path] = slide(files[path], i, content)
        if not content[-1]:
            continue
        files[f"ppt/media/fig{i:02d}.png"] = (OUT / f"fig{i:02d}.png").read_bytes()
        rel = f"ppt/slides/_rels/slide{i}.xml.rels"
        extra = relation(2, "image", f"media/fig{i:02d}.png") + relation(3, "notesSlide", f"notesSlides/notesSlide{i}.xml")
        files[rel] = files[rel].decode().replace("</Relationships>", extra+"</Relationships>")
        path = f"ppt/notesSlides/notesSlide{i}.xml"
        files[path] = notes(content[-1])
        files[f"ppt/notesSlides/_rels/notesSlide{i}.xml.rels"] = (
            f'<Relationships xmlns="{RELS}">'+relation(1,"notesMaster","notesMasters/notesMaster1.xml")
            + relation(2,"slide",f"slides/slide{i}.xml")+'</Relationships>')
        override = f'<Override PartName="/{path}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
        types = types.replace("</Types>", override+"</Types>")
    files["[Content_Types].xml"] = types
    props = files["docProps/app.xml"].decode().replace("<Notes>0", "<Notes>3")
    for i, (title, *_) in enumerate(SLIDES, 1):
        props = props.replace("PowerPoint 演示文稿", f"R{i}: {title}", 1)
    files["docProps/app.xml"] = props
    files["docProps/core.xml"] = files["docProps/core.xml"].decode().replace("<dc:title></dc:title>", f"<dc:title>{TITLE}</dc:title>")
    with ZipFile(OUT / (TITLE + ".pptx"), "w", ZIP_DEFLATED) as deck:
        for name, data in files.items():
            deck.writestr(name, data)


if __name__ == "__main__":
    main()
