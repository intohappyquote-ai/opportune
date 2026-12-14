import argparse,json,time
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support,f1_score
from sklearn.preprocessing import MultiLabelBinarizer
p=argparse.ArgumentParser();p.add_argument('--data',default='training/labeling-draft-08.json');p.add_argument('--model',choices=['tfidf','minilm'],default='tfidf');p.add_argument('--output',default='classifier-report.json');a=p.parse_args()
r=json.loads(Path(a.data).read_text())['records']; assert len({x['id'] for x in r})==len(r)
parts={s:[x for x in r if x['split']==s] for s in ['train','validation','test']}
for i,s in enumerate(parts):
 for t in list(parts)[i+1:]: assert not ({x['group'] for x in parts[s]} & {x['group'] for x in parts[t]})
classes=['activity','benefit','contest','housing','internship','job','scholarship','startup','training']; ml=MultiLabelBinarizer(classes=classes);ml.fit([classes]);
def texts(rows):return [' '.join(str(x['source'].get(k) or '')[:n] for k,n in [('서비스명',200),('서비스목적요약',500),('지원내용',900),('지원대상',300)]) for x in rows]
y={s:ml.transform([x['labels']['types'] for x in rows]) for s,rows in parts.items()};start=time.monotonic()
if a.model=='tfidf':
 v=TfidfVectorizer(analyzer='char',ngram_range=(2,4),min_df=2,max_features=60000,sublinear_tf=True); X={'train':v.fit_transform(texts(parts['train']))};X.update({s:v.transform(texts(parts[s])) for s in ['validation','test']})
else:
 from sentence_transformers import SentenceTransformer
 v=SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2',device='cpu');X={s:v.encode(texts(rows),normalize_embeddings=True,show_progress_bar=True) for s,rows in parts.items()}
probs={s:np.zeros_like(y[s],dtype=float) for s in ['validation','test']}; thresholds={}; disabled=[]
for i,c in enumerate(classes):
 if y['train'][:,i].sum()<5 or y['validation'][:,i].sum()<2:disabled.append(c);continue
 m=LogisticRegression(max_iter=1000,class_weight='balanced',random_state=53);m.fit(X['train'],y['train'][:,i]);
 for s in probs:probs[s][:,i]=m.predict_proba(X[s])[:,1]
 thresholds[c]=max(np.arange(.3,.86,.05),key=lambda t:(f1_score(y['validation'][:,i],probs['validation'][:,i]>=t,zero_division=0),t))
def report(s):
 pred=np.zeros_like(y[s]);
 for i,c in enumerate(classes):
  if c in thresholds:pred[:,i]=probs[s][:,i]>=thresholds[c]
 pr,re,f,sup=precision_recall_fscore_support(y[s],pred,zero_division=0)
 return {'micro_f1':f1_score(y[s],pred,average='micro',zero_division=0),'macro_f1':f1_score(y[s],pred,average='macro',zero_division=0),'coverage':float((pred.sum(axis=1)>0).mean()),'exact_match':float((pred==y[s]).all(axis=1).mean()),'classes':{c:{'precision':float(pr[i]),'recall':float(re[i]),'f1':float(f[i]),'support':int(sup[i])} for i,c in enumerate(classes)}}
result={'model':a.model,'label_status':'AI draft, not independently verified','thresholds':thresholds,'disabled':disabled,'validation':report('validation'),'test':report('test'),'seconds':time.monotonic()-start};Path(a.output).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
