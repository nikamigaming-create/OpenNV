from spr import *
def gui(n,which='guibig'):
    r,size,foot,seq,an=sprite(n)
    s=[q for q in seq if q[0].lower()==which][0]; a=an[s[2]]; p=pictures(r,a)[0]; im=picture(p); 
    return im,min(x[0] for x in p if x),min(x[1] for x in p if x)
