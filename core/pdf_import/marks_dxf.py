import json
C = json.load(open('pcfg.json')); S, X0, Y0 = C['S'], C['X0'], C['Y0']
M = [dict(t=m['t'], x=round((m['px'] - X0) / S, 2), y=round((m['py'] - Y0) / S, 2)) for m in json.load(open('marks_page.json'))]
json.dump(M, open('marks.json', 'w')); print('marks', len(M))
