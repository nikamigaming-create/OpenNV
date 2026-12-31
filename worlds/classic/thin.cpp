// Fewer triangles, same look. Corners are only ever joined onto other real corners, cheapest first, and every
// join is measured in game units: how far the surface moves, and how far its picture and its wear would slide.
#include <array>
#include <cmath>
#include <cstdint>
#include <queue>
#include <unordered_map>
#include <vector>
#include <algorithm>
using namespace std;
struct V{double x,y,z;};
static V operator-(V a,V b){return{a.x-b.x,a.y-b.y,a.z-b.z};}
static V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
static double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static double len(V a){return sqrt(dot(a,a));}
struct Q{double a[10]={},w=0;
    void plane(V n,double d,double k,bool count){double p[4]={n.x,n.y,n.z,d};int m=0;for(int i=0;i<4;i++)for(int j=i;j<4;j++)a[m++]+=k*p[i]*p[j];if(count)w+=k;}
    void add(const Q&o){for(int i=0;i<10;i++)a[i]+=o.a[i];w+=o.w;}
    double at(V v)const{return max(0.,a[0]*v.x*v.x+2*a[1]*v.x*v.y+2*a[2]*v.x*v.z+2*a[3]*v.x+a[4]*v.y*v.y+2*a[5]*v.y*v.z+2*a[6]*v.y+a[7]*v.z*v.z+2*a[8]*v.z+a[9]);}};
struct Job{double cost;int u,v,su,sv;bool operator<(const Job&o)const{return cost>o.cost;}};
extern "C" __declspec(dllexport) int thin(const float*pos,const float*nrm,const float*uv,const float*col,int nv,int32_t*tri,const int32_t*mat,int32_t*keep,int nt,int target,double fine,double most){
    vector<int> pid(nv);vector<V> p;
    {struct H{size_t operator()(const array<int64_t,3>&k)const{return (size_t)(k[0]*73856093ll^k[1]*19349663ll^k[2]*83492791ll);}};
     unordered_map<array<int64_t,3>,int,H> seen;seen.reserve(nv*2);
     for(int i=0;i<nv;i++){array<int64_t,3> k={llround(pos[3*i]*50.),llround(pos[3*i+1]*50.),llround(pos[3*i+2]*50.)};auto r=seen.emplace(k,(int)p.size());if(r.second)p.push_back({pos[3*i],pos[3*i+1],pos[3*i+2]});pid[i]=r.first->second;}}
    int np=(int)p.size(),alive=0;vector<vector<int>> at(np);vector<Q> q(np);vector<int> stamp(np,0);vector<char> live(nt,0),gone(np,0);
    auto P=[&](int t,int c){return pid[tri[3*t+c]];};
    auto wide=[&](V a,V b,V c){return cross(b-a,c-a);};
    auto apart=[&](int a,int b){if(a==b)return false;double s=fabs(uv[2*a]-uv[2*b])+fabs(uv[2*a+1]-uv[2*b+1]);for(int i=0;i<4;i++)s+=fabs(col[4*a+i]-col[4*b+i]);return s>.02;};
    struct E{int n=0,t=-1,o=-1,a=-1,b=-1;bool seam=false;};unordered_map<uint64_t,E> edges;edges.reserve(nt*2);
    for(int t=0;t<nt;t++){int a=P(t,0),b=P(t,1),c=P(t,2);if(a==b||b==c||c==a)continue;V n=wide(p[a],p[b],p[c]);double l=len(n);live[t]=1;alive++;for(int i:{a,b,c})at[i].push_back(t);
        if(l>1e-9){n={n.x/l,n.y/l,n.z/l};double d=-dot(n,p[a]);for(int i:{a,b,c})q[i].plane(n,d,l/6,true);}
        for(int c0=0;c0<3;c0++){int w0=tri[3*t+c0],w1=tri[3*t+(c0+1)%3],x=pid[w0],y=pid[w1];if(x>y){swap(x,y);swap(w0,w1);}auto&e=edges[(uint64_t)x<<32|(unsigned)y];if(!e.n){e.t=t;e.a=w0;e.b=w1;}else if((e.a!=w0||e.b!=w1)&&!e.seam)e.seam=mat[t]!=mat[e.t]||apart(e.a,w0)||apart(e.b,w1);if(e.n==1)e.o=t;e.n++;}}
    // Open edges and the seams of a picture hold their line.
    // A sheet drawn on both sides ends where its front folds straight onto its back.
    auto folded=[&](const E&e){if(e.n!=2)return false;V a=wide(p[P(e.t,0)],p[P(e.t,1)],p[P(e.t,2)]),b=wide(p[P(e.o,0)],p[P(e.o,1)],p[P(e.o,2)]);return dot(a,b)<-.9*len(a)*len(b);};
    for(auto&k:edges){auto&e=k.second;bool open=e.n==1||folded(e);if(!open&&!e.seam)continue;int x=(int)(k.first>>32),y=(int)(unsigned)k.first;V n=wide(p[P(e.t,0)],p[P(e.t,1)],p[P(e.t,2)]),s=p[y]-p[x],m=cross(n,s);double l=len(m),f=dot(s,s);if(l<1e-9)continue;m={m.x/l,m.y/l,m.z/l};double d=-dot(m,p[x]);for(int i:{x,y})q[i].plane(m,d,f*(open?2.:.7),false);}
    auto same=[&](int a,int b){double f=nrm[3*a]*nrm[3*b]+nrm[3*a+1]*nrm[3*b+1]+nrm[3*a+2]*nrm[3*b+2];if(f<.35)return 1e9;double s=(1-f)*.05+fabs(uv[2*a]-uv[2*b])+fabs(uv[2*a+1]-uv[2*b+1]);for(int i=0;i<4;i++)s+=fabs(col[4*a+i]-col[4*b+i]);return s;};
    vector<pair<int,int>> wed; // corner at u -> corner at v
    auto cost=[&](int u,int v,bool map)->double{
        Q s=q[u];s.add(q[v]);double g=sqrt(s.at(p[v])/max(1e-9,s.w));if(g>most)return 1e9;
        wed.clear();int left=0;
        auto to=[&](int w)->int{for(auto&r:wed)if(r.first==w)return r.second;return -1;};
        for(int t:at[u])if(live[t]){int wu=-1,wv=-1;for(int c=0;c<3;c++){int w=tri[3*t+c];if(pid[w]==u)wu=w;if(pid[w]==v)wv=w;}if(wv>=0){if(to(wu)<0)wed.push_back({wu,wv});}else left++;}
        for(int t:at[u])if(live[t]){for(int c=0;c<3;c++){int w=tri[3*t+c];if(pid[w]!=u||to(w)>=0)continue;double b=.12;int pick=-1;
            for(int s2:at[v])if(live[s2]&&mat[s2]==mat[t])for(int d=0;d<3;d++){int o=tri[3*s2+d];if(pid[o]==v){double e=same(w,o);if(e<b){b=e;pick=o;}}}
            if(pick<0)return 1e9;wed.push_back({w,pick});}}
        double slide=0;V x=p[u];
        for(int t:at[u])if(live[t]){int k=-1;bool both=false;for(int c=0;c<3;c++){int i=P(t,c);if(i==u)k=c;if(i==v)both=true;}if(both)continue;
            int w0=tri[3*t+k],w1=tri[3*t+(k+1)%3],w2=tri[3*t+(k+2)%3];V b=p[pid[w1]],c=p[pid[w2]],n0=wide(x,b,c),n1=wide(p[v],b,c);double l0=len(n0),l1=len(n1);
            double e=max({dot(b-c,b-c),dot(p[v]-b,p[v]-b),dot(p[v]-c,p[v]-c)});if(l1<e*.004)return 1e9;if(l0>1e-9&&dot(n0,n1)<.55*l0*l1)return 1e9;
            // Where the old corner lies on the new face, and what is drawn there now.
            double i1=dot(cross(b-x,c-x),n1)/(l1*l1),i2=dot(cross(c-x,p[v]-x),n1)/(l1*l1),i3=1-i1-i2;if(i1<-.02||i2<-.02||i3<-.02)continue;
            int wv=to(w0);double du=i1*uv[2*wv]+i2*uv[2*w1]+i3*uv[2*w2]-uv[2*w0],dv=i1*uv[2*wv+1]+i2*uv[2*w1+1]+i3*uv[2*w2+1]-uv[2*w0+1],dc=0;
            for(int m=0;m<4;m++)dc=max(dc,fabs(i1*col[4*wv+m]+i2*col[4*w1+m]+i3*col[4*w2+m]-col[4*w0+m]));
            double au=fabs((double)(uv[2*w1]-uv[2*w0])*(uv[2*w2+1]-uv[2*w0+1])-(double)(uv[2*w2]-uv[2*w0])*(uv[2*w1+1]-uv[2*w0+1]));
            slide=max(slide,dc*4);if(au>1e-9)slide=max(slide,.3*sqrt((du*du+dv*dv)*l0/au));}
        return max(g,slide);};
    priority_queue<Job> line;
    auto offer=[&](int u,int v){double c=cost(u,v,false);if(c<=most)line.push({c,u,v,stamp[u],stamp[v]});};
    for(auto&k:edges){int x=(int)(k.first>>32),y=(int)(unsigned)k.first;offer(x,y);offer(y,x);}
    vector<int> near;
    while(!line.empty()){
        Job j=line.top();line.pop();if(alive<=target&&j.cost>fine)break;if(gone[j.u]||gone[j.v]||stamp[j.u]!=j.su||stamp[j.v]!=j.sv)continue;
        double c=cost(j.u,j.v,true);if(c>most)continue;if(c>j.cost*1.02+1e-6){line.push({c,j.u,j.v,j.su,j.sv});continue;}
        int u=j.u,v=j.v;
        for(int t:at[u])if(live[t]){bool dead=false;for(int k=0;k<3;k++)if(P(t,k)==v)dead=true;if(dead){live[t]=0;alive--;continue;}
            for(int k=0;k<3;k++)if(pid[tri[3*t+k]]==u)for(auto&r:wed)if(r.first==tri[3*t+k]){tri[3*t+k]=r.second;break;}at[v].push_back(t);}
        at[u].clear();at[u].shrink_to_fit();gone[u]=1;q[v].add(q[u]);stamp[v]++;auto&a=at[v];a.erase(remove_if(a.begin(),a.end(),[&](int t){return !live[t];}),a.end());
        near.clear();for(int t:a)for(int k=0;k<3;k++){int i=P(t,k);if(i!=v)near.push_back(i);}sort(near.begin(),near.end());near.erase(unique(near.begin(),near.end()),near.end());
        for(int i:near){offer(i,v);offer(v,i);}
    }
    int n=0;for(int t=0;t<nt;t++)if(live[t])keep[n++]=t;return n;}

// Faces that meet at less than the crease share their light. Real corners stay sharp.
extern "C" __declspec(dllexport) void soften(const float*pos,int nv,const int32_t*tri,int nt,float*out,double crease){
    struct H{size_t operator()(const array<int64_t,3>&k)const{return (size_t)(k[0]*73856093ll^k[1]*19349663ll^k[2]*83492791ll);}};
    unordered_map<array<int64_t,3>,int,H> seen;vector<int> pid(nv);for(int i=0;i<nv;i++){array<int64_t,3> k={llround(pos[3*i]*50.),llround(pos[3*i+1]*50.),llround(pos[3*i+2]*50.)};pid[i]=seen.emplace(k,(int)seen.size()).first->second;}
    vector<vector<int>> at(seen.size());vector<V> n(nt),u(nt);auto p=[&](int w){return V{pos[3*w],pos[3*w+1],pos[3*w+2]};};
    for(int t=0;t<nt;t++){n[t]=cross(p(tri[3*t+1])-p(tri[3*t]),p(tri[3*t+2])-p(tri[3*t]));double l=max(1e-12,len(n[t]));u[t]={n[t].x/l,n[t].y/l,n[t].z/l};for(int c=0;c<3;c++)at[pid[tri[3*t+c]]].push_back(t);}
    for(int t=0;t<nt;t++)for(int c=0;c<3;c++){V s{0,0,0};for(int o:at[pid[tri[3*t+c]]])if(dot(u[o],u[t])>crease){s.x+=n[o].x;s.y+=n[o].y;s.z+=n[o].z;}double l=len(s);V r=l>1e-9?V{s.x/l,s.y/l,s.z/l}:u[t];float*q=out+9*t+3*c;q[0]=(float)r.x;q[1]=(float)r.y;q[2]=(float)r.z;}}
