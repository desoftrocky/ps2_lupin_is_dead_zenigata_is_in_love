import sys,struct
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS32,CS_MODE_LITTLE_ENDIAN
md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32+CS_MODE_LITTLE_ENDIAN)
def dis(fn,a,b):
    d=open(fn,'rb').read(); out=[]
    for addr in range(a,b,4):
        off=addr-0x100000+0x80; w=d[off:off+4]
        r=list(md.disasm(w,addr))
        out.append('%x: %s'%(addr,(r[0].mnemonic+' '+r[0].op_str) if r else '.word 0x%08x'%struct.unpack('<I',w)[0]))
    return out
if __name__=='__main__':
    print('\n'.join(dis(sys.argv[1],int(sys.argv[2],16),int(sys.argv[3],16))))
