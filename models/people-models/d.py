import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arroyo import *
np.set_printoptions(precision=4, suppress=True, linewidth=150)
P,Z,S=outer(Cut,1,112,40); Q,_,_=inner(Cut,1,90,14)
m=(P[:,0,2]<.88)&(P[:,0,2]>.70); print(P[m,0]); print(Q[:24,0]); print(Q[0]); print(Q[4]); print(hip_weights(P[m,0])['Bip01 R Thigh']); print(hip_weights(Q[:24,0])['Bip01 R Thigh'])
