"""Visual review of the Tdata3 artifact labels (final run, 2026-12-09). Photos listed here are moved out.
Rule: one artifact per photo with a correct box around the visible part of it. Close-ups that show part of
the artifact are kept (truncated object, box = visible part, the usual COCO practice). Dropped: wrong boxes,
painted copies, other objects (pedestal reliefs, Serpent/Walled column, other mosaics), wide halls with
several panels or no artifact, text-only crops.
Usage: python artifact_drop.py  (moves files to data_raw/artifacts_labelled_dropped/<class>/)"""
import shutil, sys
from pathlib import Path

DROP = {
    'ObeliskOfTheodosius':
        'com007 com017 com019 com023 com028 com031 com033 com034 com036 com038 com039 com044 com046 com050 com051 '
        'com055 com060 com070 com074 com075 com081 com085 com086 com103 com104 com106 com129 com138 com140 com141 '
        'com142 com143 com146 com149 com154 com159 com161 com164 com167 com170 com180 com193 com199 com203 com207 '
        'com210 com214 com216 com217 com218 com220 com224 com226 com229 com230 com234 com237 com248 com255 com258 '
        'com259 com260 ope003 ope006 ope012 ope017 ope022 ope024 ope025 ope028 ope029 ope030 ope033 ope035 ope036 '
        'ope037 ope040 ope041 ope042 ope043 ope044 ope045 ope046 ope047 ope048 ope049 ope050 ope051 ope052 ope053 '
        'ope055 ope057 ope058 ope059 ope060 ope061 ope062 ope063 ope064 ope065 ope066 ope067 ope068 ope069 ope070 '
        'ope077 ope078 ope081 ope086 ope089',
    'MedusaHead':
        'com034 com035 com048 com066 ope018 ope020 ope021 ope022 ope023 ope025 ope027 ope031 ope032 ope044 ope103 '
        'ope104 ope105 ope108 ope110 ope132 ope133 ope137 ope214',
    'ZoeMosaic':
        'com008 com054 com057 com063 com076 com080 com082 ope015 ope016',
    'IshtarGatePanel':
        'com020 com026 com031 com033 com034 com044 com051 com064 com066 com074 com076 com082 com083 com091 '
        'ope018 ope019 ope026 ope027 ope029 ope032 ope033 ope034 ope035 ope037 ope040 ope041 ope042 ope044 ope045 '
        'ope048 ope054 ope058 ope060 ope061 ope064 ope066 ope067 ope071 ope078 ope079 ope080 ope089 ope090 ope092 '
        'ope094 ope096 ope098 ope099 ope100 ope102 ope106 ope111 ope114 ope117 ope118 ope119 ope120 ope121 ope122 '
        'ope124 ope125 ope127 ope128 ope130',
    'DeesisMosaic':
        'com006 com010 com014 com015 com037 com041 com055 com060 com070 com079 com123 com134 ope003 ope010 ope011 '
        'ope020 ope032 ope050 ope052 ope056 ope057 ope058 ope060 ope067 ope089 ope094 ope098 ope099 ope111',
}
SRC = Path(r'C:\senior project\data_raw\artifacts_labelled')
OUT = Path(r'C:\senior project\data_raw\artifacts_labelled_dropped')
for cls, tags in DROP.items():
    moved = 0
    for t in tags.split():
        stem = f"{cls}_{'commons' if t.startswith('com') else 'openverse'}_{t[3:]}"
        for sub, ext in (('images', '.jpg'), ('labels', '.txt')):
            f = SRC / cls / sub / (stem + ext)
            if f.exists():
                (OUT / cls / sub).mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), OUT / cls / sub / f.name)
                moved += sub == 'images'
            elif sub == 'images':
                print('missing', f.name)
    left = len(list((SRC / cls / 'images').glob('*.jpg')))
    print(f'{cls}: dropped {moved}, kept {left}')
