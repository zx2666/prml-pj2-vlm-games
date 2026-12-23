"""Build the editable Chinese companion. Python 3.10+ and python-docx."""
from pathlib import Path
from docx import Document
from docx.shared import Pt,Cm,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.enum.table import WD_TABLE_ALIGNMENT
R=Path(__file__).resolve().parent
d=Document()
s=d.sections[0]
s.page_width=Cm(21)
s.page_height=Cm(29.7)
s.top_margin=Cm(2.15)
s.bottom_margin=Cm(2.05)
s.left_margin=s.right_margin=Cm(2.35)
s.header_distance=s.footer_distance=Cm(1.05)
def font(x,sz,heavy=False,cn=None):
    x.font.name='Times New Roman'
    x.font.size=Pt(sz)
    x.font.bold=heavy
    x.font.italic=False
    x.font.color.rgb=RGBColor.from_string('171A1C')
    rf=x._element.get_or_add_rPr().rFonts
    for key in list(rf.attrib):
        if 'theme' in key.lower():del rf.attrib[key]
    rf.set(qn('w:eastAsia'),cn or ('黑体' if heavy else '宋体'))
for sty,sz,heavy in [('Normal',11,False),('Heading 1',15,True),('Heading 2',12.5,True),('Caption',9.5,False),('Title',19,True)]:
    st=d.styles[sty]
    font(st,sz,heavy)
    fmt=st.paragraph_format
    fmt.space_after=Pt(5)
    fmt.space_before=Pt(6 if 'Heading' in sty else 0)
    fmt.line_spacing=1.25 if sty=='Normal' else 1.08
    for b in st._element.xpath('./w:pPr/w:pBdr'): b.getparent().remove(b)
def field(p,cmd,num='1'):
    r=p.add_run()
    for nm,val in [('fldChar','begin'),('instrText',cmd),('fldChar','separate'),('t',num),('fldChar','end')]:
        x=OxmlElement('w:'+nm)
        if nm=='fldChar':x.set(qn('w:fldCharType'),val)
        else:x.text=val
        r._r.append(x)
hp=s.header.paragraphs[0]
font(hp.add_run('复旦大学     模式识别与机器学习      G36                                         2026 秋季学期     实验与分析'),9)
fp=s.footer.paragraphs[0]
fp.alignment=Align.CENTER
field(fp,' PAGE ')
def p(tx,lead=''):
    a=d.add_paragraph()
    if lead:font(a.add_run(lead+'　'),11,True)
    import re
    tx=re.sub(r'\((\d+), (\d+)\)',r'(\1,\2)',tx)
    for phrase in re.findall(r'[^，。；！？]+[，。；！？]?|[，。；！？]',tx):
        a.add_run(phrase)
    a.paragraph_format.space_before=Pt(2)
    a.alignment=Align.LEFT
    return a
def h(tx,level=2,start=False):
    a=d.add_heading(tx,level)
    if start:a.paragraph_format.page_break_before=True
def cap(label,num,tx,before=False):
    a=d.add_paragraph(style='Caption')
    a.paragraph_format.keep_with_next=before
    a.paragraph_format.space_after=Pt(4 if before else 7)
    a.add_run(label+' '+str(num))
    a.add_run('　'+tx)
def fig(key,width,n,title):
    a=d.add_paragraph()
    a.paragraph_format.space_after=Pt(2)
    a.paragraph_format.line_spacing=1
    a.alignment=Align.CENTER
    a.paragraph_format.keep_with_next=True
    a.add_run().add_picture(str(R/'figures'/(key+'.png')),width=Cm(width))
    cap('图',n,title)
def table(n,title,rows,widths):
    cap('表',n,title,True)
    t=d.add_table(rows=0,cols=len(widths))
    t.autofit=False
    t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for col,w in zip(t.columns,widths): col.width=Cm(w)
    for j,line in enumerate(rows):
        row=t.add_row()
        if j==0:row._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for k,(c,v,w) in enumerate(zip(row.cells,line.split('|'),widths)):
            c.width=Cm(w)
            a=c.paragraphs[0]
            a.paragraph_format.space_before=Pt(3)
            a.paragraph_format.space_after=Pt(3)
            a.paragraph_format.line_spacing=1.03
            a.alignment=Align.LEFT if k==0 else Align.RIGHT
            font(a.add_run(v),9.7,j==0)
            bd=OxmlElement('w:tcBorders')
            for key in (['top','bottom'] if j==0 else (['bottom'] if j==len(rows)-1 else [])):
                e=OxmlElement('w:'+key)
                for nm,x in [('val','single'),('sz','5' if key=='bottom' and not j else '10'),('color','22282C')]:
                    e.set(qn('w:'+nm),x)
                bd.append(e)
            c._tc.get_or_add_tcPr().append(bd)
    t.rows[-1].cells[0].paragraphs[0].paragraph_format.keep_with_next=False
def note(tx):
    a=d.add_paragraph()
    a.paragraph_format.space_before=Pt(4)
    a.paragraph_format.line_spacing=1.1
    font(a.add_run(tx),9.5)
def series():
    numbering=d.part.numbering_part.element
    ident=max(int(v.get(qn('w:numId'))) for v in numbering.findall(qn('w:num')))+1
    num=OxmlElement('w:num')
    num.set(qn('w:numId'),str(ident))
    original=d.part.styles['List Number']._element.xpath('./w:pPr/w:numPr/w:numId')[0].get(qn('w:val'))
    abstract=numbering.xpath('./w:num[@w:numId="'+original+'"]/w:abstractNumId')[0].get(qn('w:val'))
    tag=OxmlElement('w:abstractNumId')
    tag.set(qn('w:val'),abstract)
    num.append(tag)
    level=OxmlElement('w:lvlOverride')
    level.set(qn('w:ilvl'),'0')
    value=OxmlElement('w:startOverride')
    value.set(qn('w:val'),'1')
    level.append(value)
    num.append(level)
    numbering.append(num)
    def point(lead,tx):
        a=p(tx,lead)
        prop=a._p.get_or_add_pPr().get_or_add_numPr()
        prop.get_or_add_ilvl().val=0
        prop.get_or_add_numId().val=ident
        a.paragraph_format.left_indent=Cm(.67)
        a.paragraph_format.first_line_indent=Cm(-.64)
    return point
a=d.add_paragraph('跨游戏泛化的主要增益来自空间定位',style='Title')
a.alignment=Align.CENTER
p('经过网格任务训练，模型在域外游戏 Snake 上的准确率从 13.80% 提高至 33.60%。净增的 99 道正确答案中，96 道来自蛇头和食物定位。动作预测仍然困难，第一步就会越界的 13 道题全部漏判。','摘要')
h('4　实验与结果',1)
p('我们用课程统一提示词和评分程序，对基座 Qwen2.5-VL-3B-Instruct（Base）和合并权重后的 Compact-400（定版）进行单轮图像问答。两者回答相同的 1,507 道题，采用贪心解码，温度和种子均为 0，最多生成 4,096 个词元。未提取到答案计错。域内成绩取 Sokoban 与 Maze 准确率的等权均值，域外成绩取未参与训练的 Snake 准确率。总体成绩按题等权计算。','评测设置。')
table(1,'严格准确率与逐题变化。增量以百分点计，纠正和退步分别表示由错转对、由对转错。',[
'游戏|题数|Base（%）|定版（%）|增量|95% 区间|纠正 / 退步',
'Sokoban|503|20.48|74.55|+54.08|[50.00, 58.63]|289 / 17',
'Maze|504|34.72|79.96|+45.24|[41.87, 48.41]|238 / 10',
'Snake|500|13.80|33.60|+19.80|[16.00, 23.80]|112 / 13',
'总体|1,507|23.03|62.77|+39.75|—|639 / 40'],[2.35,1.45,2.25,2.25,1.8,3.2,2.85])

note('增量按未舍入的准确率计算。区间来自棋盘配对自助法，详见附录 B。')
h('4.1　训练前后的域内外表现')
point=series()
point('两个域的成绩均提高，域间差距扩大。','域内均分从 27.60% 升至 77.26%，领先 Snake 的幅度从 13.80 扩大到 43.66 个百分点。基座答错的题中，定版在两款域内游戏上各纠正了约 72%，在 Snake 上只纠正了约 26%。')
point('多数增益来自答案内容的改变。','总体净增 599 题，其中 588 题来自两版均能提取答案的样本。附录 A 的案例 A 中，定版改对了玩家撞墙后的终点。案例 F 中，基座输出被截断，只能确认定版完整作答且答对，难以判断基座原本会选哪一项。')
fig('trajectory',14.2,1,'域内验证集表现。两个分支从同一检查点出发，折线只连接实测步骤。右图为 90 道转弯题的正确数。')
p('两分支使用相同的 3,200 道题、数据顺序和随机种子。Answer 仅给答案，Compact 在 600 道转弯题和 520 道距离题中增加一行算式。验证集含 653 道推箱子题和 540 道迷宫题。第 200 步 Answer 领先，最终仅 Compact-400 以 76.6163% 超过 76.60% 门槛且无程序报错、截断或答案缺失。续训前的模型在 Snake 上已达 33.60%，因此基座到定版的增益反映整个训练流程的效果。','模型选择。')
h('4.2　跨游戏迁移集中在定位任务',2,True)
p('借鉴 Xie 等（2026）按任务类别比较迁移表现的做法，我们分别考察 Snake 的五类问题，每类包含 100 张不同的棋盘。为检验模型能否复用读图能力，我们在评测后将直接询问单个标记坐标的两类题归为定位组，与其余三类比较。')
fig('paired',15.5,2,'各类 Snake 题的准确率与逐题变化。右图蓝色为纠正，橙色为退步。动作题要求预测给定序列的结果。')
point=series()
point('净增的 99 题中有 96 题来自定位。','在蛇头和食物定位中，定版纠正 101 题、退步 5 题。案例 C 改对了行号，案例 D 则丢失原本正确的列号。定版答错的 87 道定位题中，有 74 道仍答对一个坐标分量。')
point('题型占比影响域外总分。','定位组提高 48 个百分点，其他三类合计提高 1 个百分点，后者的 95% 区间为 [−1.7, 4.0]（表 4）。按照当前题量，0.4 × 48 + 0.6 × 1 = 19.8。保持各题型准确率不变，降低定位题占比就会缩小总体增益。')
point('三种棋盘尺寸都呈现定位优势。','蛇头和食物定位在各尺寸上均有改善。即使只看最小的棋盘，动作准确率仍保持不变，两版也都没有答对蛇长题。蛇长和坐标均需自由作答，仅凭回答格式也难以解释这种差异。')
fig('grid_action',15.3,3,'左图为分尺寸的准确率增量（百分点），每格 26 至 41 题。右图的行和列分别表示真实事件与预测事件，依次为越界、撞蛇身、吃到食物和无终止事件。')
p('定版从未预测越界。逐图核对蛇头和第一步指令后，我们找到 13 道首步越界题，定版全部漏判。案例 H 中，蛇头已在最底行，第一步向下。基座正确预测越界，定版却选择撞到蛇身。此时游戏已经结束，后续指令不会执行，长序列推演的困难无法解释这次退步。','首步就能判定部分错误。')
h('5　讨论',1,True)
h('5.1　模型的答案有多依赖当前棋盘？')
p('模型只要改变最常给出的答案，就可能提高得分。为了估计这个因素能解释多少改善，我们在相同题型、相同棋盘尺寸内随机重排预测，保留各答案的出现频率。每组含 n 题，将所有预测与所有标准答案逐一配对，匹配总数除以 n 即为该组重排后的期望正确数。按尺寸相加得到表 2。重排同时切断了答案与图像、指令的联系。')
table(2,'Snake 各题型实际答对题数与组内重排期望。每类共 100 题。',[
'模型与条件|蛇头定位|食物定位|蛇长|动作结果|最短距离',
'Base 实测|13|4|1|38|13',
'Base 重排期望|1.64|0.59|3.20|35.38|13.00',
'Compact-400 实测|53|60|5|37|13',
'Compact-400 重排期望|3.19|3.53|8.39|39.08|13.00'],[4.5,2.4,2.4,1.75,2.5,2.6])

note('坐标按有符号整数对解析，所有样本均与官方判分一致。期望合计使用未舍入的数值。')
p('定版实际答对 113 道定位题，打乱对应关系后期望只答对 6.71 题。仅靠常用答案很难获得这样的成绩。训练任务与 Snake 共用行列坐标，读出单个标记的位置可能是跨游戏复用的操作。现有实验还无法区分各类训练数据的贡献。','定位答案与具体棋盘密切相关。')
fig('length',14.1,4,'蛇长预测。最常见答案从 5 移至真实长度的下限 10。右图按真实长度分组，比较平均绝对误差。')
p('蛇长预测的平均绝对误差降低了 3.74 格，重排后仍降低 3.56 格。案例 G 中，蛇长为 20 格，模型从猜 5 格变成猜 10 格，恰好都是各自最常给出的答案。这种误差缩小不足以证明计数能力增强。最短距离题的行为更明确，两版始终答 −1，漏掉全部 87 道可达题，包括只需三步的案例 B。','常用答案的变化解释了大部分蛇长误差降幅。')
p('定版 82 次选择撞到蛇身，37 道答对的题中有 35 道属于此类。在这 100 题上，固定选撞到蛇身就能答对 45 题。这个事后对照说明，总分很容易受到高频选项影响，单凭动作准确率难以判断模型是否掌握了事件规则。','选项偏好影响动作得分。')
h('6　结论与局限',1)
p('跨游戏迁移最明显的能力是定位。Snake 每张图只有一道题，无法判断定位答对时模型能否用好坐标。参考 Li 等（2026）的视觉模拟对照实验，后续可在同一批新棋盘上分别询问蛇头位置和首步结果，再直接给出正确起点重测。若仍出错，可分别对下一格坐标和事件标签评分，区分移动更新与事件分类的错误。')
h('附录 A　典型案例与行为变化',1,True)
p('按行为类别选择样例，各类取编号最小的未用棋盘。A 至 F 沿用评测脚本的筛选结果，G 和 H 分别补充蛇长误差缩小与首步越界退步。样例用于解释现象，频率由完整测试集统计。坐标从 0 开始，先行后列。')
fig('snake_cases',15.9,5,'黄色为蛇头，蓝色为蛇身，红色为食物。C、D 对照定位纠正和退步，G 检查计数，B 检验可达性。')
p('C 中，列号始终为 6，行号从 5 改为黄色格所在的第 1 行。D 中，行号一直正确，列号却从 5 改成 1。评分器已接受基座多写的括号，退步发生在坐标本身。','C、D　定位的得与失')
p('从上到下逐行数，含蛇头分别占 2、3、5、5、5 格，共 20 格。两次预测均为各自最常用的答案，误差虽缩小，却都没数对。','G　常用答案的影响')
p('从 (6,2) 向右两步、向下一步即可到达 (7,4)，全程避开蛇身。三步恰好达到曼哈顿距离下界，足以排除两次“不可达”的判断。','B　可手算的反例')
fig('state_cases',15.9,6,'H 的第一步决定结果。E 对同一迷宫独立提问两次。A、F 分别展示状态判断纠正与截断后恢复作答。')
p('蛇头位于 5 × 5 棋盘的 (4,2)，向下即进入棋盘外的第 5 行。基座答越界，定版答撞到蛇身，这是 13 道首步越界题中唯一的退步。','H　首步越界')
p('基座选 A，定版改选正确路线 D。向右三步、向下四步只有两段，应转弯一次。另问转弯数时它写出 4−1=3，减法正确，输入的段数已错。','E　选对路却数错转弯')
p('A 从 (5,6) 上下抵消，两次向右均被墙挡住，向上两次后向右仍受阻，左移至 (3,5)，选 7。F 的箱子独立移动，从 (2,1) 依次右、左、左、下、左，到 (3,1)，选 4。基座在 F 中达到生成上限，无法推断其原本会选什么。','A、F　两类纠正')
table(3,'各例的提取答案与标准答案。E 列为转弯数，A 和 F 为选项编号，破折号表示未提取到答案。',[
'案例|C|D|G|B|H|E|A|F',
'Base|(5,6)|(1,5)|5|−1|越界|4|4|—',
'Compact-400|(1,6)|(1,1)|10|−1|撞蛇身|3|7|4',
'标准答案|(1,6)|(1,5)|20|3|越界|1|7|4'],[3.25,2,2,1.35,1.35,2.3,1.3,1.3,1.3])
h('附录 B　同图核查与统计方法',1,True)
fig('performance',13.6,7,'转弯题仅占 Maze 的六分之一。定版在 Maze 上答错 101 题，其中 74 道是转弯题。')
p('参考 Zhang 等（2025）对空间回答一致性的检验，我们将 84 张迷宫图各自对应的选路题和转弯题配对。定版选对了全部路线。在由错转对的 70 道选路题中，仅 8 张图的转弯题也由错转对，58 张图上两版都数错，另有 4 张图由对转错。案例 E 属于这 58 张图。','选对路线后，转弯次数仍容易数错。')
p('每道题的正确路线均比另外四个选项少一步，仅数方向词即可选对全部路线。现有输出无法确认模型实际采用了这一线索。另一方面，统计正确路线的方向变化可以复原全部转弯题答案。独立提问时，定版 84 次减法都算对了，却只有 10 次给出正确的段数。后续可让干扰项与正确选项等长，检验模型对长度线索的依赖。','选项长度提供了额外线索。')
table(4,'Snake 题型间的探索性对比。最后一行用定位增量减去其余题型的增量。',[
'任务组|Base|定版|增量（百分点）|95% 区间',
'蛇头与食物定位|17/200|113/200|+48.0|[40.5, 55.5]',
'蛇长、动作与距离|52/300|55/300|+1.0|[−1.7, 4.0]',
'增量之差|—|—|+47.0|[39.0, 55.0]'],[4.65,2.25,2.35,3.6,3.3])

p('按棋盘有放回地抽样，保留同图全部问题及两版预测。表 1 分别抽取 126、84、500 张棋盘，重复 2,000 次。表 4 在每类 Snake 题内抽取 100 张棋盘，固定题型权重，重复 10,000 次。随机种子为 42，取 2.5% 和 97.5% 分位数。区间描述固定模型下的棋盘抽样波动。','统计方法。')
p('基座缺失的 30 个答案均来自 Sokoban，其中 25 个被截断。定版在这 30 题中答对 11 题。作业 21511 使用一张 RTX 4090 D，耗时 9 分 33 秒。基座和定版分别答对 347 和 946 题，历史记录为 344 和 945 题，差异原因待查。早期开发曾查看测试结果，最后四个候选仅按域内验证集排名。单个训练种子和一款域外游戏限制了结论的适用范围。','复现范围。')
h('参考文献')
note('Li, L., et al. (2026). Unfolding Spatial Cognition: Evaluating Multimodal Models on Visual Simulations. ICLR.')
note('Xie, Y., et al. (2026). Play to Generalize: Learning to Reason Through Game Play. ICLR.')
note('Zhang, Z., et al. (2025). Do Vision-Language Models Represent Space and How? Evaluating Spatial Frame of Reference under Ambiguities. ICLR.')
d.core_properties.author='G36'
d.core_properties.title='跨游戏泛化的主要增益来自空间定位'
d.save(R/'Role04_CN_v6.docx')

