import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_kstartup_feed import feed,ROW,REGISTRY
from copy import deepcopy
assert REGISTRY['sources']['kstartup']['deploymentStatus']!='approved'
row=deepcopy(ROW)
row['title']='격리검증 창업 지원'
result,_=feed.build({'metadata':{'count':1},'data':[row]},REGISTRY)
feed.atomic_write(sys.argv[1],result)
