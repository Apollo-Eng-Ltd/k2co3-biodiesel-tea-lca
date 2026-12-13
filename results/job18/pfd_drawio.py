"""Paper 4, Fig. 1: process flow diagram in the style of the group's draw.io PFDs (A3 sheet, draw.io P&ID
stencils, equipment list and title block). Writes <stem>.drawio (editable in draw.io) and <stem>.svg, a preview
drawn from the same draw.io stencils. Topology: CWVO base case (job 7 j7b); tags and names: job 8 equipment list.
Usage: python3 pfd_drawio.py <stem>
"""
import sys, os, math
from xml.sax.saxutils import escape, quoteattr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stencil_svg import stencil, render_stencil, render_column

STEM = sys.argv[1] if len(sys.argv) > 1 else 'Fig1_PFD_A3'
PW, PH = 1654, 1169            # A3 landscape, draw.io units
FONT = 'Helvetica'
JOURNAL = os.environ.get('PFD_MODE') == 'journal'   # journal figure: drawing only, larger type
FS = 13 if JOURNAL else 8      # drawing labels
LW = 1.3 if JOURNAL else 1

P = 'mxgraph.pid.'
SH = {
    'tank': P + 'vessels.tank_(covered)',
    'pump': P + 'pumps.centrifugal_pump_1',
    'jkt': P + 'vessels.jacketed_mixing_vessel',
    'tube': P + 'vessels.vessel_(dished_ends,_heating-cooling_jacket)',
    'cent': P + 'centrifuges.centrifuge_(high_speed)',
    'heat': P + 'heat_exchangers.heater',
    'cool': P + 'heat_exchangers.condenser',
    'reb': P + 'heat_exchangers.reboiler',
    'drum': P + 'vessels.drum_or_condenser',
    'vac': P + 'pumps.vacuum_pump',
    'comp': P + 'pumps.gas_compressor',
}

cells = {}      # name -> dict
order = []
edges = []
texts = []
rects = []      # (x, y, w, h, dashed, lw)
lines_plain = []  # title block rules


def add(tag, kind, x, y, w, h, lab=None, flip=False):
    cells[tag] = dict(tag=tag, kind=kind, x=x, y=y, w=w, h=h, flip=flip)
    order.append(tag)
    if lab is not None:
        lx, ly, al = lab
        texts.append(dict(x=lx, y=ly, s=tag, al=al, fs=FS))


def pt(tag, fx, fy):
    c = cells[tag]
    return (c['x'] + fx * c['w'], c['y'] + fy * c['h'])


def edge(pts, src=None, tgt=None, arrow=True, dashed=False):
    edges.append(dict(pts=[tuple(map(float, p)) for p in pts], src=src, tgt=tgt, arrow=arrow, dashed=dashed))


def text(x, y, s, al='l', fs=FS, bold=False, w=None):
    texts.append(dict(x=x, y=y, s=s, al=al, fs=fs, bold=bold, w=w))


# ------------------------------------------------------------------ layout
yA = 380   # main process level, row A

# feed oil
add('TK-101', 'tank', 40, 352, 70, 52, (75, 414, 'c'))
add('P-101', 'pump', 130, 375, 36, 34, (148, 419, 'c'))
text(14, 332, 'Oil')
edge([(14, 342), (75, 342), (75, 352)], tgt='TK-101')
edge([pt('TK-101', 0.952, 0.0)[0:1] + (392,), (130.4, 392)], 'TK-101', 'P-101')

# acid esterification (Jatropha oil only)
rects.append((190, 160, 365, 340, True, 1))
text(198, 171, 'Acid esterification, three passes (Jatropha oil only)', fs=FS * 0.94)
add('T-201', 'coltray', 215, 200, 30, 120, (210, 235, 'r'))
add('E-201', 'cool', 245, 180, 30, 30, (260, 220, 'c'))
add('E-202', 'reb', 262, 330, 44, 16, (284, 356, 'c'))
add('R-201', 'jkt', 330, 337, 55, 96, None)
text(335, 447, 'R-201 to R-203', al='r')
add('V-201', 'drum', 410, 437, 75, 26, None)
text(447, 475, 'V-201 to V-203', al='c')
# oil P-101 -> R-201
edge([(166, 380), (335.3, 380)], 'P-101', 'R-201')
# R-201 -> V-201
edge([pt('R-201', 0.5, 0.949), (357.5, 450), (410, 450)], 'R-201', 'V-201')
# V-201 light phase -> E-101
edge([pt('V-201', 0.5, 0), (447.5, yA), (569.9, yA)], 'V-201', 'E-101')
# V-201 acid layer -> T-201
edge([pt('V-201', 0.5, 1), (447.5, 488), (200, 488), (200, 280), (215, 280)], 'V-201', 'T-201')
# T-201 top -> E-201 -> methanol back to R-201
edge([(230, 200), (230, 195), (248.7, 195)], 'T-201', 'E-201')
edge([(271.3, 195), (357.4, 195), (357.4, 337)], 'E-201', 'R-201')
text(352, 222, 'CH₃OH', al='r')
# H2SO4 make-up
text(398, 222, 'H₂SO₄')
edge([(400, 232), (400, 300), (365, 300), (365, 342)], tgt='R-201')
# T-201 reboiler and bottoms
edge([(230, 320), (230, 340.9), (262, 340.9)], 'T-201', 'E-202')
edge([(281.8, 330), (281.8, 300), (245, 300)], 'E-202', 'T-201')
edge([(306, 337.3), (318, 337.3), (318, 250)], 'E-202')
text(318, 242, 'Acid wastewater', al='c')

# oil preheater, catalyst preparation, R-101
add('E-101', 'heat', 565, 360, 40, 40, (585, 410, 'c'))
add('R-101', 'jkt', 640, 337, 55, 96, (667, 445, 'c'))
edge([(600.1, yA), (645.4, yA)], 'E-101', 'R-101')
add('TK-102', 'tank', 470, 60, 60, 45, (500, 115, 'c'))
add('P-102', 'pump', 545, 75, 30, 28, (560, 112, 'c'))
add('TK-106', 'tank', 620, 22, 55, 40, (692, 40, 'l'))
add('M-101', 'jkt', 640, 112, 55, 96, (700, 205, 'l'))
add('P-103', 'pump', 700, 232, 30, 28, (715, 270, 'c'))
text(428, 66, 'CH₃OH')
edge([(428, 76), (500, 76), (500, 60)], tgt='TK-102')
edge([(527.2, 92), (545.3, 92)], 'TK-102', 'P-102')
edge([(575, 79.2), (590, 79.2), (590, 141), (645.4, 141)], 'P-102', 'M-101')
text(600, 16, 'K₂CO₃')
edge([(600, 26), (600, 30), (620, 30)], arrow=False)
edge([(647.5, 30), (647.5, 22)], arrow=False)
edge([(647.5, 62), (647.5, 72), (667.4, 72), (667.4, 112)], 'TK-106', 'M-101')
edge([pt('M-101', 0.5, 0.949), (667.5, 246), (700.3, 246)], 'M-101', 'P-103')
edge([(730, 236.2), (745, 236.2), (745, 300), (667.4, 300), (667.4, 337)], 'P-103', 'R-101')

# CATSEP, R-102
add('S-101', 'cent', 760, 345, 50, 55, (757, 410, 'r'))
edge([pt('R-101', 0.9, 0.3), (760, 365.8)], 'R-101', 'S-101')
edge([(785, 345), (785, 315)], 'S-101')
text(785, 307, 'CO₂', al='c')
add('R-102', 'tube', 850, 327, 40, 90, (870, 428, 'c'))
edge([(810, 372), (850, 372)], 'S-101', 'R-102')
# solids: recycle and purge
edge([(785, 400), (785, 455)], 'S-101', arrow=False)
edge([(785, 455), (785, 490), (830, 490)])
text(834, 490, 'K₂CO₃ purge')
edge([(785, 455), (740, 455), (740, 520), (615, 520), (615, 164), (645.4, 164)], tgt='M-101')

# T-101 methanol recovery
add('T-101', 'coltray', 960, 200, 40, 250, (955, 330, 'r'))
edge([(870, 327), (870, 290), (960, 290)], 'R-102', 'T-101')
add('E-103', 'cool', 1010, 140, 40, 40, (1030, 132, 'c'))
add('V-R101', 'drum', 1075, 149, 60, 22, (1105, 140, 'c'))
add('C-102', 'vac', 1040, 79, 44, 22, (1062, 71, 'c'))
add('P-104', 'pump', 1090, 192, 30, 28, (1105, 229, 'c'))
add('P-106', 'pump', 1160, 192, 30, 28, (1175, 229, 'c'))
edge([(980, 200), (980, 160), (1015, 160)], 'T-101', 'E-103')
edge([(1045, 160), (1075, 160)], 'E-103', 'V-R101')
edge([(1105, 149), (1105, 90), (1084, 90)], 'V-R101', 'C-102')
edge([(1040, 90), (1015, 90)])
text(1011, 90, 'Vent', al='r')
edge([(1105, 171), (1105, 182), (1080, 182), (1080, 206), (1090.3, 206)], 'V-R101', 'P-104')
edge([(1120, 196.2), (1135, 196.2), (1135, 240), (1000, 240)], 'P-104', 'T-101')
edge([(1125, 171), (1125, 177), (1150, 177), (1150, 206), (1160.3, 206)], 'V-R101', 'P-106')
edge([(1190, 196.2), (1200, 196.2), (1200, 12), (720, 12), (720, 160), (690.2, 160)], 'P-106', 'M-101')
text(1000, 22, 'Methanol recycle', al='c')
# reboiler and bottoms
add('E-104', 'reb', 1010, 452, 60, 22, (1076, 470, 'l'))
edge([(980, 450), (980, 467)], 'T-101', arrow=False)
edge([(980, 467), (1010, 467)], tgt='E-104')
edge([(1037, 452), (1037, 420), (1000, 420)], 'E-104', 'T-101')
add('P-105', 'pump', 1000, 492, 30, 28, (1015, 530, 'c'))
edge([(980, 467), (980, 506), (1000.3, 506)], tgt='P-105')
add('E-105', 'cool', 1060, 476, 40, 40, (1080, 524, 'c'))
edge([(1030, 496.2), (1065, 496.2)], 'P-105', 'E-105')

# decanting and washing
add('V-101', 'drum', 1130, 482, 95, 30, (1177, 474, 'c'))
edge([(1095, 496.2), (1130, 497)], 'E-105', 'V-101')
add('P-107', 'pump', 1240, 432, 30, 28, (1255, 469, 'c'))
edge([pt('V-101', 0.94, 0), (1219, 446), (1240.3, 446)], 'V-101', 'P-107')
add('V-103', 'drum', 1300, 421.2, 90, 30, (1345, 413, 'c'))
edge([(1270, 436.2), (1300, 436.2)], 'P-107', 'V-103')
# wash water
add('P-112', 'pump', 1270, 300, 30, 28, (1285, 337, 'c'))
add('E-102', 'heat', 1325, 290, 32, 32, (1341, 282, 'c'))
text(1214, 304, 'Water')
edge([(1240, 314), (1270.3, 314)], tgt='P-112')
edge([(1300, 304.2), (1329, 304.2)], 'P-112', 'E-102')
edge([(1353, 306), (1365, 306), (1365, 421.2)], 'E-102', 'V-103')
add('V-104', 'colcommon', 1440, 360, 34, 90, (1480, 405, 'l'))
edge([(1390, 436.2), (1440, 436.2)], 'V-103', 'V-104')
add('P-111', 'pump', 1500, 300, 30, 28, (1515, 337, 'c'))
edge([(1457, 360), (1457, 314), (1500.3, 314)], 'V-104', 'P-111')
add('TK-103', 'tank', 1555, 280, 60, 45, (1585, 335, 'c'))
edge([(1530, 304.2), (1557.8, 304.2)], 'P-111', 'TK-103')
edge([(1615, 293), (1640, 293)])
text(1590, 270, 'Biodiesel', al='l')
edge([(1457, 450), (1457, 480), (1500, 480)], 'V-104')
text(1504, 480, 'Residue to boiler')
# wash water to wastewater tank (row B)
edge([(1345, 451.2), (1345, 560), (1560, 560), (1560, 840)], 'V-103', 'TK-107')
text(1349, 552, 'Wash water')

# glycerol phase: to row B
add('P-108', 'pump', 1185, 528, 30, 28, (1200, 566, 'c'))
edge([(1177.5, 512), (1177.5, 542), (1185.3, 542)], 'V-101', 'P-108')
edge([(1215, 532.2), (1225, 532.2), (1225, 590), (40, 590), (40, 760), (80.2, 760)], 'P-108', 'R-103')

# ------------------------------------------------------------------ row B (glycerol train)
yB = 760
add('R-103', 'jkt', 75, 717, 55, 96, (102, 825, 'c'))
add('TK-105', 'tank', 155, 610, 55, 40, (182, 660, 'c'))
add('P-113', 'pump', 225, 640, 28, 26, (239, 676, 'c'))
edge([(207.4, 630), (218, 630), (218, 653), (225.3, 653)], 'TK-105', 'P-113')
edge([(253, 643.9), (265, 643.9), (265, 700), (102.4, 700), (102.4, 717)], 'P-113', 'R-103')
text(182, 592, 'H₂SO₄', al='c')
edge([(182, 600), (182, 610)], tgt='TK-105')
add('S-102', 'cent', 190, 720, 50, 55, (245, 780, 'l'))
edge([pt('R-103', 0.9, 0.45), (190, 760.2)], 'R-103', 'S-102')
edge([(215, 775), (215, 830)], 'S-102')
text(215, 840, 'K₂SO₄', al='c')
add('E-106', 'heat', 280, 745, 32, 32, (296, 737, 'c'))
edge([(240, 744.5), (260, 744.5), (260, 761), (284, 761)], 'S-102', 'E-106')
add('V-105', 'colcommon', 345, 700, 34, 90, (340, 695, 'r'))
edge([(308, 761), (345, 761)], 'E-106', 'V-105')
# flash vapour: compressor, condenser, drying column
add('C-101', 'comp', 410, 650, 44, 26, (432, 642, 'c'), flip=True)
edge([(362, 700), (362, 667), (410, 667)], 'V-105', 'C-101')
add('E-107', 'cool', 480, 647, 34, 34, (497, 640, 'c'))
edge([(454, 667.5), (484, 667.5)], 'C-101', 'E-107')
add('T-102', 'coltray', 570, 640, 32, 200, (565, 745, 'r'))
edge([(510, 664), (540, 664), (540, 720), (570, 720)], 'E-107', 'T-102')
add('E-108', 'cool', 615, 602, 32, 32, (631, 596, 'c'))
add('V-R102', 'drum', 670, 610, 50, 18, (695, 603, 'c'))
add('P-114', 'pump', 690, 640, 28, 26, (704, 676, 'c'))
edge([(586, 640), (586, 618), (619, 618)], 'T-102', 'E-108')
edge([(643, 618), (670, 619)], 'E-108', 'V-R102')
edge([(680, 628), (680, 653), (690.3, 653)], 'V-R102', 'P-114')
edge([(718, 643.9), (730, 643.9), (730, 690), (602, 690)], 'P-114', 'T-102')
# methanol from drying column to M-101
edge([(720, 619), (760, 619), (760, 575), (627, 575), (627, 152), (645.4, 152)], 'V-R102', 'M-101')
text(764, 600, 'Methanol to M-101', fs=FS * 0.94)
add('E-109', 'reb', 615, 850, 50, 18, (670, 865, 'l'))
edge([(586, 840), (586, 862), (615, 862)], 'T-102', 'E-109')
edge([(637.5, 850), (637.5, 815), (602, 815)], 'E-109', 'T-102')
add('P-115', 'pump', 690, 880, 28, 26, (704, 916, 'c'))
edge([(586, 862), (586, 893), (690.3, 893)], tgt='P-115')
edge([(718, 883.9), (740, 883.9), (740, 935), (1500, 935), (1500, 865), (1532.8, 865)], 'P-115', 'TK-107')
# flash liquid: organic decanter, glycerol product
add('P-109', 'pump', 380, 810, 30, 28, (395, 847, 'c'))
edge([(362, 790), (362, 824), (380.3, 824)], 'V-105', 'P-109')
add('V-102', 'drum', 440, 800, 70, 24, (514, 828, 'l'))
edge([(410, 814.2), (440, 812)], 'P-109', 'V-102')
edge([(475, 800), (475, 785), (540, 785)], 'V-102')
text(538, 773, 'Organic phase to boiler', al='r')
add('P-110', 'pump', 490, 845, 28, 26, (504, 881, 'c'))
edge([(475, 824), (475, 858), (490.3, 858)], 'V-102', 'P-110')
add('TK-104', 'tank', 505, 895, 55, 40, (532, 944, 'c'))
edge([(518, 848.9), (532.5, 848.9), (532.5, 895)], 'P-110', 'TK-104')
edge([(557.5, 915), (580, 915)])
text(584, 915, 'Glycerol')
# wastewater tank
add('TK-107', 'tank', 1530, 840, 60, 50, (1600, 865, 'l'))
edge([(1590, 880), (1620, 880), (1620, 920)])
text(1645, 933, 'Wastewater', al='r')

# spread row B to the right: everything below y 600 right of x 330 (except the wastewater tank) moves by DX
DX = 200
def _mv(x, y): return (x + DX, y) if (y >= 600 and 330 <= x < 1400) else (x, y)
for c in cells.values():
    if c['y'] >= 600 and 330 <= c['x'] < 1400: c['x'] += DX
for t in texts:
    if 590 <= t['y'] < 950 and 330 <= t['x'] < 1400: t['x'] += DX
for e in edges:
    e['pts'] = [_mv(*q) for q in e['pts']]
    if e['src'] == 'V-R102' and e['tgt'] == 'M-101':
        e['pts'][2] = (e['pts'][2][0] + DX, e['pts'][2][1])

# larger type in the journal figure: move tag labels away from their symbols
if JOURNAL:
    grow = FS - 8
    for t in texts:
        c = cells.get(t['s'])
        if c is None or t['y'] >= 960: continue
        if t['al'] == 'c':
            if t['y'] > c['y'] + c['h']: t['y'] += grow * 0.6
            elif t['y'] < c['y']: t['y'] -= grow * 0.6
        elif t['al'] == 'l': t['x'] += grow * 0.2
        else: t['x'] -= grow * 0.2

# ------------------------------------------------------------------ equipment list and title block
NAMES = {
    'C-101': 'Flash-vapour compressor', 'C-102': 'T-101 vacuum pump', 'E-101': 'Oil preheater',
    'E-102': 'Wash-water heater', 'E-103': 'T-101 condenser', 'E-104': 'T-101 reboiler',
    'E-105': 'T-101 bottoms cooler', 'E-106': 'Glycerol flash heater', 'E-107': 'Flash-vapour condenser',
    'E-108': 'T-102 condenser', 'E-109': 'T-102 reboiler', 'E-201': 'T-201 condenser', 'E-202': 'T-201 reboiler',
    'M-101': 'K₂CO₃-methanol mixing tank', 'P-101': 'Oil feed pump', 'P-102': 'Methanol feed pump',
    'P-103': 'Catalyst slurry pump', 'P-104': 'T-101 reflux pump', 'P-105': 'T-101 bottoms pump',
    'P-106': 'Methanol recycle pump', 'P-107': 'Ester phase pump', 'P-108': 'Glycerol phase pump',
    'P-109': 'Flash liquid pump', 'P-110': 'Glycerol product pump', 'P-111': 'FAME product pump',
    'P-112': 'Wash-water pump', 'P-113': 'H₂SO₄ dosing pump', 'P-114': 'T-102 reflux pump',
    'P-115': 'T-102 bottoms pump', 'R-101': 'FFA neutralisation reactor', 'R-102': 'Transesterification reactor',
    'R-103': 'Soap neutralisation tank', 'R-201 to R-203': 'Acid esterification reactors',
    'S-101': 'K₂CO₃ centrifuge', 'S-102': 'K₂SO₄ centrifuge', 'T-101': 'Methanol recovery column',
    'T-102': 'Methanol drying column', 'T-201': 'Esterification methanol column', 'TK-101': 'Oil feed tank',
    'TK-102': 'Methanol tank', 'TK-103': 'FAME product tank', 'TK-104': 'Glycerol tank', 'TK-105': 'H₂SO₄ tank',
    'TK-106': 'K₂CO₃ silo', 'TK-107': 'Wastewater tank', 'V-101': 'Ester-glycerol decanter',
    'V-102': 'Glycerol-organic decanter', 'V-103': 'Water-wash settler', 'V-104': 'FAME purification drum',
    'V-105': 'Glycerol flash drum', 'V-201 to V-203': 'Esterification settlers', 'V-R101': 'T-101 reflux drum',
    'V-R102': 'T-102 reflux drum',
}
shown = set(order) | {'R-201 to R-203', 'V-201 to V-203'}
shown -= {'R-201', 'V-201'}
missing = sorted(shown - set(NAMES)); extra = sorted(set(NAMES) - shown)
assert not missing and not extra, (missing, extra)


def sortkey(t):
    a, b = t.split('-', 1)
    return (a, b)


items = sorted(NAMES, key=sortkey)
BY0 = 965; BY1 = 1145; BX0 = 22; BX1 = 1632
rects.append((BX0, BY0, BX1 - BX0, BY1 - BY0, False, 3))
TB0 = 1080   # title block left edge
lines_plain.append(((TB0, BY0), (TB0, BY1), 3))
# equipment list: 4 column pairs
per = math.ceil(len(items) / 4)
colx = [BX0 + 10 + k * 263 for k in range(4)]
for k in range(4):
    text(colx[k], BY0 + 12, 'Equipment ID', fs=7, bold=True)
    text(colx[k] + 72, BY0 + 12, 'Name', fs=7, bold=True)
    for i, t in enumerate(items[k * per:(k + 1) * per]):
        y = BY0 + 25 + i * 9.6
        text(colx[k], y, t, fs=7)
        text(colx[k] + 72, y, NAMES[t], fs=7)
# title block rows
rows_y = [BY0, BY0 + 40, BY0 + 62, BY0 + 84, BY0 + 118, BY0 + 140, BY1]
for y in rows_y[1:-1]:
    lines_plain.append(((TB0, y), (BX1, y), 3))
lines_plain.append(((TB0 + 82, BY0), (TB0 + 82, BY0 + 40), 3))
lines_plain.append(((TB0 + 205, BY0), (TB0 + 205, BY0 + 40), 3))
lines_plain.append(((BX1 - 110, BY0 + 84), (BX1 - 110, BY1), 3))
lines_plain.append(((TB0 + 135, BY0 + 118), (TB0 + 135, BY0 + 140), 3))
lines_plain.append(((TB0 + 200, BY0 + 140), (TB0 + 200, BY1), 3))
TBF = 9
text(TB0 + 6, BY0 + 12, 'PROPERTY', fs=TBF, bold=True); text(TB0 + 6, BY0 + 24, 'OF:', fs=TBF, bold=True)
text(TB0 + 88, BY0 + 12, 'COLLEGE &', fs=TBF, bold=True); text(TB0 + 88, BY0 + 24, 'INSTITUTION:', fs=TBF, bold=True)
text(TB0 + 211, BY0 + 12, 'FUNDER & COLLABORATORS:', fs=TBF, bold=True)
text(TB0 + 6, BY0 + 51, 'PROJECT:', fs=TBF, bold=True)
text(TB0 + 70, BY0 + 51, 'BIODIESEL PRODUCTION WITH UNSUPPORTED K₂CO₃', fs=TBF, bold=True)
text(TB0 + 6, BY0 + 73, 'TITLE:', fs=TBF, bold=True)
text(TB0 + 70, BY0 + 73, 'PROCESS FLOW DIAGRAM, 10,000 t/y FAME PLANT', fs=TBF, bold=True)
text(TB0 + 6, BY0 + 95, 'DRAWN', fs=TBF, bold=True); text(TB0 + 6, BY0 + 107, 'BY:', fs=TBF, bold=True)
text(TB0 + 70, BY0 + 101, 'DR. PATRICK BOAKYE & TEAM', fs=TBF, bold=True)
text(BX1 - 104, BY0 + 101, 'SCALE:', fs=TBF, bold=True); text(BX1 - 50, BY0 + 101, 'N.T.S.', fs=TBF, bold=True)
text(TB0 + 6, BY0 + 129, 'DATE:', fs=TBF, bold=True)
text(TB0 + 45, BY0 + 129, '09/12/2026', fs=TBF, bold=True)
text(TB0 + 141, BY0 + 129, 'DRAWING NO.', fs=TBF, bold=True)
text(BX1 - 104, BY0 + 129, 'SIZE:', fs=TBF, bold=True); text(BX1 - 50, BY0 + 129, 'A3', fs=TBF, bold=True)
text(TB0 + 6, BY0 + 151, 'NOTE:', fs=TBF, bold=True)
text(TB0 + 206, BY0 + 151, 'SHEET: 1 OF 1', fs=TBF, bold=True)
text(BX1 - 104, BY0 + 151, 'REVISION: 1', fs=TBF, bold=True)

# ------------------------------------------------------------------ SVG preview
COL_KIND = {'coltray': 'tray', 'colcommon': 'common'}


def jumps(eds):
    """For each edge, crossing points with edges drawn before it (horizontal segment of the later edge jumps)."""
    out = []
    for k, e in enumerate(eds):
        js = []
        for i in range(len(e['pts']) - 1):
            (x0, y0), (x1, y1) = e['pts'][i], e['pts'][i + 1]
            for e2 in eds[:k]:
                for j in range(len(e2['pts']) - 1):
                    (a0, b0), (a1, b1) = e2['pts'][j], e2['pts'][j + 1]
                    if abs(y0 - y1) < 1e-6 and abs(a0 - a1) < 1e-6:      # this horizontal, other vertical
                        if min(x0, x1) + 4 < a0 < max(x0, x1) - 4 and min(b0, b1) + 1 < y0 < max(b0, b1) - 1:
                            js.append((i, a0, y0))
                    elif abs(x0 - x1) < 1e-6 and abs(b0 - b1) < 1e-6:    # this vertical, other horizontal
                        if min(y0, y1) + 4 < b0 < max(y0, y1) - 4 and min(a0, a1) + 1 < x0 < max(a0, a1) - 1:
                            js.append((i, x0, b0))
        out.append(js)
    return out


def edge_path(e, js, r=4):
    p = e['pts']
    d = [f'M{p[0][0]:.1f},{p[0][1]:.1f}']
    for i in range(1, len(p)):
        (x0, y0), (x1, y1) = p[i - 1], p[i]
        here = sorted([j for j in js if j[0] == i - 1], key=lambda j: math.hypot(j[1] - x0, j[2] - y0))
        for _, cx, cy in here:
            if abs(y0 - y1) < 1e-6:
                s = 1 if x1 > x0 else -1
                d.append(f'L{cx - s * r:.1f},{cy:.1f} A{r},{r} 0 0 {1 if s > 0 else 0} {cx + s * r:.1f},{cy:.1f}')
            else:
                s = 1 if y1 > y0 else -1
                d.append(f'L{cx:.1f},{cy - s * r:.1f} A{r},{r} 0 0 {0 if s > 0 else 1} {cx:.1f},{cy + s * r:.1f}')
        d.append(f'L{x1:.1f},{y1:.1f}')
    return ' '.join(d)


def build_svg():
    H = 958 if JOURNAL else PH
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW}" height="{H}" viewBox="0 0 {PW} {H}" font-family="{FONT}, Arial, sans-serif">',
         '<defs><marker id="ar" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="black"/></marker></defs>',
         f'<rect width="{PW}" height="{H}" fill="white"/>']
    for (x, y, w, h, dashed, lw) in rects:
        if JOURNAL and y >= 960: continue
        da = ' stroke-dasharray="6,4"' if dashed else ''
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="black" stroke-width="{lw}"{da}/>')
    for (a, b, lw) in lines_plain:
        if JOURNAL: continue
        o.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="black" stroke-width="{lw}"/>')
    J = jumps(edges)
    for e, js in zip(edges, J):
        mk = ' marker-end="url(#ar)"' if e['arrow'] else ''
        o.append(f'<path d="{edge_path(e, js)}" fill="none" stroke="black" stroke-width="{LW}"{mk}/>')
    for t in order:
        c = cells[t]
        if c['kind'] in COL_KIND:
            o += render_column(c['x'], c['y'], c['w'], c['h'], COL_KIND[c['kind']], sw=LW)
        else:
            o += render_stencil(stencil(SH[c['kind']]), c['x'], c['y'], c['w'], c['h'], sw=LW, flipH=c['flip'])
    anch = {'l': 'start', 'c': 'middle', 'r': 'end'}
    for t in texts:
        if JOURNAL and t['y'] >= 960: continue
        fw = ' font-weight="bold"' if t.get('bold') else ''
        o.append(f'<text x="{t["x"]}" y="{t["y"]}" font-size="{t["fs"]}" text-anchor="{anch[t["al"]]}" dominant-baseline="central"{fw}>{escape(t["s"])}</text>')
    o.append('</svg>')
    return '\n'.join(o)


# ------------------------------------------------------------------ draw.io
def build_drawio():
    out = ['<mxfile host="app.diagrams.net"><diagram id="pfd" name="Fig1_PFD">'
           f'<mxGraphModel dx="1400" dy="900" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{PW}" pageHeight="{PH}" math="0" shadow="0">'
           '<root><mxCell id="0"/><mxCell id="1" parent="0"/>']
    n = [0]

    def nid():
        n[0] += 1
        return f'c{n[0]}'
    for (x, y, w, h, dashed, lw) in rects:
        out.append(f'<mxCell id="{nid()}" value="" style="rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth={lw};dashed={1 if dashed else 0};" vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    for (a, b, lw) in lines_plain:
        out.append(f'<mxCell id="{nid()}" value="" style="endArrow=none;html=1;strokeColor=#000000;strokeWidth={lw};" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="{a[0]}" y="{a[1]}" as="sourcePoint"/><mxPoint x="{b[0]}" y="{b[1]}" as="targetPoint"/></mxGeometry></mxCell>')
    ids = {}
    for t in order:
        c = cells[t]; i = 'eq_' + t.replace('-', '_'); ids[t] = i
        if c['kind'] in COL_KIND:
            st = f'shape=mxgraph.pid2misc.column;columnType={COL_KIND[c["kind"]]};html=1;outlineConnect=0;dashed=0;'
        else:
            st = f'shape={SH[c["kind"]]};html=1;outlineConnect=0;dashed=0;' + ('flipH=1;' if c['flip'] else '')
        st += 'fillColor=#ffffff;strokeColor=#000000;strokeWidth=1;'
        out.append(f'<mxCell id="{i}" value="" style="{st}" vertex="1" parent="1"><mxGeometry x="{c["x"]}" y="{c["y"]}" width="{c["w"]}" height="{c["h"]}" as="geometry"/></mxCell>')
    for e in edges:
        p = e['pts']
        st = ('edgeStyle=none;rounded=0;html=1;strokeColor=#000000;strokeWidth=1;jumpStyle=arc;jumpSize=8;'
              + ('endArrow=block;endFill=1;endSize=5;' if e['arrow'] else 'endArrow=none;') + ('dashed=1;' if e['dashed'] else ''))
        attrs = ''
        if e['src']:
            c = cells[e['src']]
            st += f'exitX={(p[0][0] - c["x"]) / c["w"]:.4f};exitY={(p[0][1] - c["y"]) / c["h"]:.4f};exitDx=0;exitDy=0;exitPerimeter=0;'
            attrs += f' source="{ids[e["src"]]}"'
        if e['tgt']:
            c = cells[e['tgt']]
            st += f'entryX={(p[-1][0] - c["x"]) / c["w"]:.4f};entryY={(p[-1][1] - c["y"]) / c["h"]:.4f};entryDx=0;entryDy=0;entryPerimeter=0;'
            attrs += f' target="{ids[e["tgt"]]}"'
        mids = ''.join(f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in p[1:-1])
        out.append(f'<mxCell id="{nid()}" value="" style="{st}" edge="1" parent="1"{attrs}><mxGeometry relative="1" as="geometry">'
                   f'<mxPoint x="{p[0][0]:.1f}" y="{p[0][1]:.1f}" as="sourcePoint"/><mxPoint x="{p[-1][0]:.1f}" y="{p[-1][1]:.1f}" as="targetPoint"/>'
                   + (f'<Array as="points">{mids}</Array>' if mids else '') + '</mxGeometry></mxCell>')
    for t in texts:
        w = 220; h = t['fs'] * 1.6
        x = {'l': t['x'], 'c': t['x'] - w / 2, 'r': t['x'] - w}[t['al']]
        al = {'l': 'left', 'c': 'center', 'r': 'right'}[t['al']]
        st = (f'text;html=1;align={al};verticalAlign=middle;spacing=0;fontFamily={FONT};fontSize={t["fs"]};fontColor=#000000;'
              + ('fontStyle=1;' if t.get('bold') else '') + 'resizable=1;')
        out.append(f'<mxCell id="{nid()}" value={quoteattr(escape(t["s"]))} style="{st}" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{t["y"] - h / 2:.1f}" width="{w}" height="{h:.1f}" as="geometry"/></mxCell>')
    out.append('</root></mxGraphModel></diagram></mxfile>')
    return '\n'.join(out)


open(STEM + '.svg', 'w').write(build_svg())
if not JOURNAL:
    open(STEM + '.drawio', 'w').write(build_drawio())
print('cells', len(order), 'edges', len(edges), 'texts', len(texts), 'items', len(items))
