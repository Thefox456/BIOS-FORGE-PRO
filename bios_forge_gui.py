#!/usr/bin/env python3
"""
BIOSForge v3.1  -  Universal BIOS Toolkit
==========================================
Tabs: File Ops | NVRAM | CFG Lock | Logo | Flash Descriptor |
      Boot Guard/ACM | Disassembler | Script IDE | Database |
      String Editor | Patch Studio | Batch | Workspace | Integrity |
      OC & Unlock | Undervolting | Brand Profiles | Settings | About

Run:  pip install PyQt5
      python bios_forge_gui.py    (Run as Administrator on Windows)
"""

import sys, os, re, struct, hashlib, ctypes, platform, threading
import subprocess, math, json, difflib, time, traceback
import urllib.request as _ureq
from pathlib import Path
from typing import Optional, List, Tuple, Dict, Any
from dataclasses import dataclass, field
from enum import Enum

try:
    from PyQt5.QtWidgets import (
        QApplication, QMainWindow, QWidget, QTabWidget, QVBoxLayout,
        QHBoxLayout, QLabel, QPushButton, QFileDialog, QTextEdit,
        QLineEdit, QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox,
        QGroupBox, QGridLayout, QSplitter, QTreeWidget, QTreeWidgetItem,
        QTableWidget, QTableWidgetItem, QMessageBox, QProgressBar,
        QListWidget, QListWidgetItem, QHeaderView, QPlainTextEdit,
        QStatusBar, QAbstractItemView, QScrollArea, QFrame, QSlider,
        QTabBar, QAction, QMenuBar, QSizePolicy
    )
    from PyQt5.QtCore import Qt, QThread, pyqtSignal, QSettings, QTimer, QSize
    from PyQt5.QtGui import (QFont, QColor, QPalette, QPixmap, QImage,
        QSyntaxHighlighter, QTextCharFormat, QTextCursor)
except ImportError:
    print("ERROR: PyQt5 not found.  Run:  pip install PyQt5")
    sys.exit(1)

# ── Palette ──────────────────────────────────────────────────────────────────
C_BG,C_BG2,C_BG3 = "#1D1D20","#28282C","#333338"
C_FG,C_FG2       = "#FBFBFF","#909094"
C_ACCENT,C_GREEN = "#A1C9F4","#8DE5A1"
C_ORANGE,C_RED   = "#FFB482","#FF9F9B"
C_YELLOW,C_PURPLE= "#FFD400","#D0BBFF"
C_BORDER         = "#44444A"

DARK_STYLE = (
    f"QMainWindow,QWidget{{background:{C_BG};color:{C_FG};"
    f"font-family:Segoe UI,Arial,sans-serif;font-size:13px;}}"
    f"QTabWidget::pane{{border:1px solid {C_BORDER};background:{C_BG2};}}"
    f"QTabBar::tab{{background:{C_BG3};color:{C_FG2};padding:7px 14px;"
    f"border:1px solid {C_BORDER};margin-right:2px;border-radius:4px 4px 0 0;}}"
    f"QTabBar::tab:selected{{background:{C_ACCENT};color:{C_BG};font-weight:bold;}}"
    f"QTabBar::tab:hover{{background:{C_BG2};color:{C_FG};}}"
    f"QPushButton{{background:{C_BG3};color:{C_FG};border:1px solid {C_BORDER};"
    f"padding:6px 14px;border-radius:5px;}}"
    f"QPushButton:hover{{background:{C_ACCENT};color:{C_BG};}}"
    f"QLineEdit,QTextEdit,QPlainTextEdit,QSpinBox,QDoubleSpinBox,QComboBox{{"
    f"background:{C_BG3};color:{C_FG};border:1px solid {C_BORDER};"
    f"border-radius:4px;padding:4px;}}"
    f"QGroupBox{{border:1px solid {C_BORDER};border-radius:6px;margin-top:12px;"
    f"padding-top:8px;color:{C_FG2};}}"
    f"QGroupBox::title{{subcontrol-origin:margin;left:10px;color:{C_ACCENT};"
    f"font-weight:bold;}}"
    f"QLabel{{color:{C_FG};}}"
    f"QTreeWidget,QListWidget,QTableWidget{{background:{C_BG2};color:{C_FG};"
    f"border:1px solid {C_BORDER};alternate-background-color:{C_BG3};}}"
    f"QTreeWidget::item:selected,QListWidget::item:selected,"
    f"QTableWidget::item:selected{{background:{C_ACCENT};color:{C_BG};}}"
    f"QHeaderView::section{{background:{C_BG3};color:{C_ACCENT};"
    f"border:1px solid {C_BORDER};padding:4px;font-weight:bold;}}"
    f"QProgressBar{{background:{C_BG3};border:1px solid {C_BORDER};"
    f"border-radius:4px;text-align:center;color:{C_FG};}}"
    f"QProgressBar::chunk{{background:{C_GREEN};border-radius:4px;}}"
    f"QStatusBar{{background:{C_BG2};color:{C_FG2};border-top:1px solid {C_BORDER};}}"
    f"QSplitter::handle{{background:{C_BORDER};}}"
    f"QScrollBar:vertical{{background:{C_BG2};width:10px;border-radius:5px;}}"
    f"QScrollBar::handle:vertical{{background:{C_BG3};border-radius:5px;min-height:20px;}}"
)

def mono_font(sz=11):
    f=QFont("Consolas"); f.setPointSize(sz); f.setFixedPitch(True); return f

def section_label(txt):
    l=QLabel(txt)
    l.setStyleSheet(f"color:{C_ACCENT};font-weight:bold;font-size:14px;"
                    f"padding:4px 0;border-bottom:1px solid {C_BORDER};")
    return l

def _btn(label, tip=""):
    b = QPushButton(label)
    if tip: b.setToolTip(tip)
    return b

# ═══════════════════════════════════════════════════════════════════════════════
#  BIOS CORE ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
class FirmwareFamily(Enum):
    AMI_APTIO="AMI Aptio"; INSYDE_H2O="Insyde H2O"
    PHOENIX="Phoenix SecureCore"; UNKNOWN="Unknown"

class OEMBrand(Enum):
    DELL="Dell"; HP="HP"; LENOVO="Lenovo"; ASUS="ASUS"; ACER="Acer"
    MSI="MSI"; GIGABYTE="Gigabyte"; SAMSUNG="Samsung"; RAZER="Razer"
    TOSHIBA="Toshiba"; SONY="Sony"; HUAWEI="Huawei"
    FRAMEWORK="Framework"; LG="LG"; XIAOMI="Xiaomi"; UNKNOWN="Unknown"

@dataclass
class BIOSInfo:
    file_path:str=""; file_size:int=0
    firmware_family:FirmwareFamily=FirmwareFamily.UNKNOWN
    oem_brand:OEMBrand=OEMBrand.UNKNOWN
    bios_version:str="Unknown"; bios_date:str="Unknown"
    checksum_valid:Optional[bool]=None; sha256:str=""
    regions:List[Dict]=field(default_factory=list); raw_data:bytes=b""

_AMI=[b'_FVH',b'$FFF',b'APTIO',b'AMI']
_INSYDE=[b'$IFM',b'$IBIOSI$',b'INSYDE',b'H2OFFT']
_PHOENIX=[b'FLASH\x00',b'SecureCore',b'PHOENIX']

def detect_firmware(d):
    s=d[:min(len(d),2<<20)]
    for m in _AMI:
        if m in s: return FirmwareFamily.AMI_APTIO
    for m in _INSYDE:
        if m in s: return FirmwareFamily.INSYDE_H2O
    for m in _PHOENIX:
        if m in s: return FirmwareFamily.PHOENIX
    return FirmwareFamily.UNKNOWN

_BMAP={
    OEMBrand.DELL:[b'DELL',b'Dell Inc'],OEMBrand.HP:[b'HEWLETT',b'HP Inc'],
    OEMBrand.LENOVO:[b'LENOVO',b'ThinkPad',b'IdeaPad'],OEMBrand.ASUS:[b'ASUS',b'ASUSTeK'],
    OEMBrand.ACER:[b'ACER',b'Acer Inc'],OEMBrand.MSI:[b'MSI ',b'Micro-Star'],
    OEMBrand.GIGABYTE:[b'GIGABYTE',b'GIGA-BYTE'],OEMBrand.SAMSUNG:[b'SAMSUNG'],
    OEMBrand.RAZER:[b'RAZER'],OEMBrand.TOSHIBA:[b'TOSHIBA',b'Dynabook'],
    OEMBrand.SONY:[b'SONY',b'VAIO'],OEMBrand.HUAWEI:[b'HUAWEI',b'HONOR'],
    OEMBrand.FRAMEWORK:[b'FRAMEWORK'],OEMBrand.LG:[b'LG ELEC'],OEMBrand.XIAOMI:[b'XIAOMI'],
}

def detect_brand(d):
    u=d[:min(len(d),4<<20)].upper()
    for brand,sigs in _BMAP.items():
        for s in sigs:
            if s.upper() in u: return brand
    return OEMBrand.UNKNOWN

def parse_bios_file(path):
    with open(path,'rb') as f: data=f.read()
    info=BIOSInfo(file_path=path,raw_data=data,file_size=len(data),
                  sha256=hashlib.sha256(data).hexdigest())
    info.firmware_family=detect_firmware(data)
    info.oem_brand=detect_brand(data)
    m=re.findall(rb'[A-Z0-9]{2,8}[._\-]?[0-9]{1,3}[._][0-9]{1,3}',data[:2<<20])
    info.bios_version=m[0].decode('ascii','replace') if m else "Unknown"
    m2=re.search(rb'(\d{2}/\d{2}/\d{4})',data[:4<<20])
    info.bios_date=m2.group(1).decode() if m2 else "Unknown"
    if info.firmware_family==FirmwareFamily.AMI_APTIO and len(data)>=512:
        info.checksum_valid=(sum(data)&0xFF)==0
    regs=[];off=0
    while off<len(data)-40 and len(regs)<64:
        idx=data.find(b'_FVH',off)
        if idx==-1: break
        fs=idx-0x28
        if fs>=0:
            try:
                fl=struct.unpack_from('<Q',data,fs+32)[0]
                if 0x1000<fl<0x4000000: regs.append({"name":f"FV@{fs:#010x}","offset":fs,"size":fl})
            except: pass
        off=idx+4
    info.regions=[{"name":"Full Image","offset":0,"size":len(data)}]+regs
    return info

def write_bios_file(path,data):
    with open(path,'wb') as f: f.write(data)

def hex_dump(data,offset=0,length=512):
    chunk=data[offset:offset+length];lines=[]
    for i in range(0,len(chunk),16):
        row=chunk[i:i+16]
        lines.append(f"{offset+i:08X}  {' '.join(f'{b:02X}' for b in row):<47}  "
                     f"{''.join(chr(b) if 32<=b<127 else '.' for b in row)}")
    return '\n'.join(lines)

def extract_strings(data,min_len=4):
    res=[];i=0
    while i<len(data):
        s=i;chars=[]
        while i<len(data) and 32<=data[i]<127: chars.append(data[i]);i+=1
        if len(chars)>=min_len: res.append((s,bytes(chars).decode('ascii','replace')))
        i+=1
    return res

def patch_bytes(data,offset,new_bytes):
    d=bytearray(data)
    d[offset:offset+len(new_bytes)]=new_bytes
    return bytes(d)

# ═══════════════════════════════════════════════════════════════════════════════
#  NVRAM ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
EFI_GUID_DB={
    "8BE4DF61-93CA-11D2-AA0D-00E098032B8C":"EFI_GLOBAL_VARIABLE",
    "4B47D616-A8D6-4552-9D44-CCAD2E0F4CF9":"AMI_SETUP_GUID",
    "EC87D643-EBA4-4BB5-A1E5-3F3E36B20DA9":"AMI_NVRAM_MAIN",
    "1274A2B4-D5A0-4C52-B3B7-4C5E4E7AC92B":"DELL_SETUP_GUID",
    "A04A27F4-DF00-4D42-B552-39511302113D":"HP_SETUP_GUID",
    "F400D4F4-4571-4B8B-8750-5AE0BA4C0F57":"LENOVO_SETUP_GUID",
    "7235C51C-0C80-4CAB-87AC-3B084A6304B8":"SETUP_VOLATILE",
    "3B3B8F4B-0DF2-4567-B35C-3E47F2F8C5E6":"ASUS_SETUP_GUID",
}
LOCAL_GUID_DB=dict(EFI_GUID_DB)

@dataclass
class EFIVariable:
    guid:str=""; name:str=""; attributes:int=0
    data:bytes=b""; offset:int=0; state:int=0; size:int=0
    @property
    def guid_name(self): return LOCAL_GUID_DB.get(self.guid,"Unknown")
    @property
    def attr_str(self):
        a=self.attributes; fl=[]
        if a&1: fl.append("NV")
        if a&2: fl.append("BS")
        if a&4: fl.append("RT")
        return "+".join(fl) if fl else f"0x{a:02X}"

def _guid_str(d,o):
    d1,d2,d3=struct.unpack_from('<IHH',d,o)
    d4=d[o+8:o+16]
    return f"{d1:08X}-{d2:04X}-{d3:04X}-{d4[0]:02X}{d4[1]:02X}-{''.join(f'{b:02X}' for b in d4[2:])}"

def parse_nvram_vars(data):
    res=[];pos_set=set()
    for m in [b'$VSS',b'\xAA\x55\xFE\xFF',b'$NVS']:
        p=0
        while True:
            idx=data.find(m,p)
            if idx==-1: break
            pos_set.add(idx);p=idx+1
    for so in sorted(pos_set):
        off=so+28;seen=set();lim=min(len(data),so+0x100000)
        while off<lim-32:
            try:
                if struct.unpack_from('<H',data,off)[0]!=0x55AA: off+=1;continue
                at=struct.unpack_from('<I',data,off+4)[0]
                ns=struct.unpack_from('<I',data,off+8)[0]
                ds=struct.unpack_from('<I',data,off+12)[0]
                if ns==0 or ns>512 or ds>0x10000: off+=2;continue
                gd=_guid_str(data,off+16)
                ne=off+32;nd=ne+ns;dd=nd+ds
                if dd>len(data): off+=2;continue
                try: nm=data[ne:nd].decode('utf-16-le').rstrip('\x00')
                except: nm=data[ne:nd].hex()
                vd=data[nd:dd];k=(gd,nm,off)
                if k not in seen and nm:
                    seen.add(k)
                    res.append(EFIVariable(guid=gd,name=nm,attributes=at,data=vd,
                                           offset=off,state=data[off+2],size=dd-off))
                off=dd+(4-(dd%4))%4
            except: off+=2
    return res

# ═══════════════════════════════════════════════════════════════════════════════
#  CFG LOCK DETECTOR
# ═══════════════════════════════════════════════════════════════════════════════
_CFG_PATS=[(b'CFG Lock',"CFG Lock string"),(b'CfgLock',"CfgLock string"),
            (b'MSR 0xE2',"MSR 0xE2 ref"),(b'ConfigureLock',"ConfigureLock")]
_CFG_OFFS={"Dell":[0x3E,0x40],"HP":[0x43,0x45],"Lenovo":[0xDA,0xDC],
            "ASUS":[0x44,0x46],"Acer":[0x3C,0x3E],"MSI":[0x39,0x3B],
            "Gigabyte":[0x3B,0x3D],"Razer":[0x55,0x57],"Framework":[0x3A,0x3C]}

def detect_cfg_lock(data,brand_name=""):
    hits=[]
    for pat,desc in _CFG_PATS:
        off=0
        while True:
            idx=data.find(pat,off)
            if idx==-1: break
            hits.append({"pattern":desc,"offset":idx,"hex":data[idx:idx+16].hex()})
            off=idx+1
    locked=None
    if hits:
        locked=True
        for h in hits:
            ctx=data[max(0,h["offset"]-4):h["offset"]+20]
            if b'\x00' in ctx[8:12]: locked=False;break
    offsets=_CFG_OFFS.get(brand_name,[])
    return {"found":len(hits)>0,"locked":locked,"hits":hits[:20],"known_offsets":offsets}

def read_msr_e2():
    if platform.system()!="Windows": return None
    try:
        import ctypes
        k=ctypes.windll.kernel32
        d=k.CreateFileW("\\\\.\\WinRing0x64",0xC0000000,0,None,3,0,None)
        if d==-1: return None
        buf=ctypes.create_string_buffer(8)
        iob=ctypes.c_ulong(0)
        k.DeviceIoControl(d,0x9C402084,ctypes.byref(ctypes.c_ulong(0xE2)),4,buf,8,ctypes.byref(iob),None)
        k.CloseHandle(d)
        return struct.unpack('<Q',buf.raw)[0]
    except: return None

# ═══════════════════════════════════════════════════════════════════════════════
#  LOGO ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
_LOGO_SIGS=[
    (b'\x42\x4D',"BMP",2),
    (b'\xFF\xD8\xFF',"JPEG",3),
    (b'\x89\x50\x4E\x47',"PNG",4),
    (b'\x47\x49\x46\x38',"GIF",4),
]
AMI_LOGO_GUID=b'\x05\xb1\x47\x33\xb9\x36\x4e\x4e\xb9\x6f\xa5\x42\x85\x7f\x6b\xa7'

@dataclass
class LogoEntry:
    fmt:str=""; offset:int=0; size:int=0; data:bytes=b""

def extract_logos(data):
    logos=[]
    for sig,fmt,slen in _LOGO_SIGS:
        off=0
        while True:
            idx=data.find(sig,off)
            if idx==-1: break
            chunk=data[idx:idx+0x200000]
            if fmt=="BMP" and len(chunk)>6:
                try:
                    sz=struct.unpack_from('<I',chunk,2)[0]
                    if 1024<sz<0x200000: logos.append(LogoEntry(fmt=fmt,offset=idx,size=sz,data=chunk[:sz]))
                except: pass
            elif fmt=="JPEG":
                end=chunk.find(b'\xFF\xD9')
                if end!=-1 and end>100: logos.append(LogoEntry(fmt=fmt,offset=idx,size=end+2,data=chunk[:end+2]))
            elif fmt=="PNG":
                end=chunk.find(b'IEND')
                if end!=-1: logos.append(LogoEntry(fmt=fmt,offset=idx,size=end+8,data=chunk[:end+8]))
            off=idx+1
    seen=set();uniq=[]
    for l in logos:
        if l.offset not in seen: seen.add(l.offset);uniq.append(l)
    return uniq[:32]

def replace_logo(data,logo,new_bytes):
    if len(new_bytes)>logo.size:
        raise ValueError(f"New logo ({len(new_bytes)}B) exceeds slot ({logo.size}B)")
    d=bytearray(data)
    d[logo.offset:logo.offset+logo.size]=new_bytes+b'\xFF'*(logo.size-len(new_bytes))
    return bytes(d)

# ═══════════════════════════════════════════════════════════════════════════════
#  INTEL FLASH DESCRIPTOR
# ═══════════════════════════════════════════════════════════════════════════════
IFD_SIG=b'\x5A\xA5\xF0\x0F'
IFD_REGIONS=["Descriptor","BIOS","ME","GbE","Platform","Reserved5","Reserved6","Reserved7",
              "EC","Reserved9","Reserved10"]
IFD_MASTERS=["BIOS CPU","ME","GbE","Reserved","EC"]

@dataclass
class IFDRegion:
    name:str=""; base:int=0; limit:int=0; offset:int=0; size:int=0; present:bool=False

def parse_ifd(data):
    idx=data.find(IFD_SIG)
    if idx==-1: return None
    base=idx-16 if idx>=16 else idx
    regions=[]
    frba_off=struct.unpack_from('<B',data,base+0x14)[0]<<4
    for i,name in enumerate(IFD_REGIONS):
        off=base+frba_off+i*4
        if off+4>len(data): break
        val=struct.unpack_from('<I',data,off)[0]
        rbase=(val&0xFFF)<<12; rlim=((val>>16)&0xFFF)<<12|0xFFF
        present=val!=0 and val!=0xFFFFFFFF
        regions.append(IFDRegion(name=name,base=rbase,limit=rlim,
                                  offset=rbase,size=(rlim-rbase+1) if present else 0,
                                  present=present))
    masters=[]
    fmba_off=struct.unpack_from('<B',data,base+0x16)[0]<<4
    for i,name in enumerate(IFD_MASTERS):
        off=base+fmba_off+i*4
        if off+4>len(data): break
        val=struct.unpack_from('<I',data,off)[0]
        ra=(val>>8)&0x1FF; wa=(val>>20)&0x1FF
        masters.append({"name":name,"read_access":ra,"write_access":wa})
    return {"ifd_offset":base,"regions":regions,"masters":masters}

def unlock_ifd_host_access(data):
    idx=data.find(IFD_SIG)
    if idx==-1: raise ValueError("No IFD signature found")
    base=idx-16 if idx>=16 else idx
    d=bytearray(data)
    fmba_off=struct.unpack_from('<B',d,base+0x16)[0]<<4
    # BIOS master: full read/write to all regions
    struct.pack_into('<I',d,base+fmba_off,0x00FF0FFF)
    return bytes(d)

# ═══════════════════════════════════════════════════════════════════════════════
#  BOOT GUARD / ACM / CAPSULE
# ═══════════════════════════════════════════════════════════════════════════════
FIT_SIG=b'_FIT_   '
FIT_TYPES={0x0:"FIT Header",0x1:"Microcode",0x2:"Startup ACM",0x7:"BIOS Startup",
            0x8:"TPM Policy",0x9:"BIOS Policy",0xA:"TXT Policy",0xB:"Key Manifest",
            0xC:"Boot Policy",0x2F:"BIOS Guard"}
CAP_GUID=b'\xbd\x86\x66\x3b\x76\x0d\x30\x40\xb7\x0e\xb5\x51\x9e\x2f\xc5\xa0'

@dataclass
class FITEntry:
    fit_type:int=0; address:int=0; size:int=0; version:int=0
    @property
    def type_name(self): return FIT_TYPES.get(self.fit_type,f"Type 0x{self.fit_type:02X}")

@dataclass
class BootGuardInfo:
    fit_present:bool=False; fit_offset:int=0
    entries:List[FITEntry]=field(default_factory=list)
    has_acm:bool=False; has_km:bool=False; has_bpm:bool=False
    profile:str="Unknown"; capsule_present:bool=False

def parse_fit_and_bootguard(data):
    info=BootGuardInfo()
    idx=data.find(FIT_SIG)
    if idx==-1: return info
    info.fit_present=True;info.fit_offset=idx
    try:
        count=struct.unpack_from('<I',data,idx+8)[0]&0xFFFFFF
        for i in range(min(count,64)):
            off=idx+i*16
            if off+16>len(data): break
            addr=struct.unpack_from('<Q',data,off)[0]
            sz=struct.unpack_from('<I',data,off+8)[0]&0xFFFFFF
            ver=struct.unpack_from('<H',data,off+12)[0]
            ft=data[off+14]
            e=FITEntry(fit_type=ft,address=addr,size=sz,version=ver)
            info.entries.append(e)
            if ft==0x2: info.has_acm=True
            if ft==0xB: info.has_km=True
            if ft==0xC: info.has_bpm=True
    except: pass
    if info.has_acm and info.has_km and info.has_bpm: info.profile="Boot Guard Enabled (ACM+KM+BPM)"
    elif info.has_acm: info.profile="ACM Only"
    else: info.profile="No Boot Guard"
    info.capsule_present=CAP_GUID in data[:0x100]
    return info

# ═══════════════════════════════════════════════════════════════════════════════
#  DISASSEMBLER (lightweight x86-64 opcode decoder)
# ═══════════════════════════════════════════════════════════════════════════════
X86_OPS={
    0x90:"NOP",0xC3:"RET",0xCC:"INT3",0xCB:"RETF",0xF4:"HLT",0xFA:"CLI",0xFB:"STI",
    0x50:"PUSH RAX",0x51:"PUSH RCX",0x52:"PUSH RDX",0x53:"PUSH RBX",
    0x58:"POP RAX",0x59:"POP RCX",0x5A:"POP RDX",0x5B:"POP RBX",
    0x89:"MOV r/m,r",0x8B:"MOV r,r/m",0x8D:"LEA",
    0xE8:"CALL rel32",0xE9:"JMP rel32",0xEB:"JMP rel8",
    0x74:"JZ rel8",0x75:"JNZ rel8",0x72:"JB rel8",0x73:"JAE rel8",
    0x0F:"2-byte escape",0xFF:"GRP5",
}

@dataclass
class DisasmLine:
    offset:int=0; bytes_hex:str=""; mnemonic:str=""; operands:str=""

def disassemble_chunk(data,offset=0,count=64):
    lines=[];i=offset
    while i<len(data) and len(lines)<count:
        b=data[i]
        mn=X86_OPS.get(b,f"DB 0x{b:02X}")
        op=""
        if b in (0xE8,0xE9) and i+4<len(data):
            rel=struct.unpack_from('<i',data,i+1)[0]
            op=f"0x{(i+5+rel)&0xFFFFFFFF:08X}";raw=data[i:i+5];i+=5
        elif b==0xEB and i+1<len(data):
            rel=struct.unpack_from('b',data,i+1)[0]
            op=f"0x{(i+2+rel)&0xFFFFFFFF:08X}";raw=data[i:i+2];i+=2
        elif b in (0x74,0x75,0x72,0x73) and i+1<len(data):
            rel=struct.unpack_from('b',data,i+1)[0]
            op=f"0x{(i+2+rel)&0xFFFFFFFF:08X}";raw=data[i:i+2];i+=2
        else: raw=data[i:i+1];i+=1
        lines.append(DisasmLine(offset=i-len(raw),
                                bytes_hex=' '.join(f'{x:02X}' for x in raw),
                                mnemonic=mn,operands=op))
    return lines

def scan_uefi_modules(data):
    mods=[];off=0
    while True:
        idx=data.find(b'MZ',off)
        if idx==-1: break
        if idx+64<len(data):
            pe_off_raw=data[idx+0x3C:idx+0x40]
            if len(pe_off_raw)==4:
                pe_off=struct.unpack('<I',pe_off_raw)[0]
                if 0<pe_off<0x1000 and idx+pe_off+4<len(data):
                    if data[idx+pe_off:idx+pe_off+4]==b'PE\x00\x00':
                        mods.append({"offset":idx,"pe_offset":pe_off})
        off=idx+2
    return mods[:64]

# ═══════════════════════════════════════════════════════════════════════════════
#  INTEGRITY CHECKER
# ═══════════════════════════════════════════════════════════════════════════════
def verify_firmware_integrity(data,path=""):
    r={"path":path,"size":len(data),
       "sha256":hashlib.sha256(data).hexdigest(),
       "sha1":hashlib.sha1(data).hexdigest(),
       "md5":hashlib.md5(data).hexdigest(),
       "ifd_present":IFD_SIG in data,
       "fit_present":FIT_SIG in data,
       "fvh_count":data.count(b'_FVH'),
       "size_ok":len(data) in (0x100000,0x200000,0x400000,0x800000,0x1000000),
       "score":0,"issues":[]}
    sc=100
    if not r["ifd_present"]: r["issues"].append("No Intel Flash Descriptor");sc-=20
    if not r["fit_present"]: r["issues"].append("No FIT table");sc-=10
    if r["fvh_count"]==0: r["issues"].append("No Firmware Volumes (_FVH)");sc-=20
    if not r["size_ok"]:
        r["issues"].append(f"Unusual size: {len(data):,} bytes");sc-=15
    if (sum(data)&0xFF)!=0: r["issues"].append("Non-zero byte checksum");sc-=5
    r["score"]=max(0,sc)
    return r

# ═══════════════════════════════════════════════════════════════════════════════
#  PATCH SCRIPT ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
SCRIPT_TEMPLATE=(
    "# BIOSForge Patch Script\n"
    "# Available: data (bytearray), find(pat), find_all(pat), write_u8(off,val),\n"
    "#            write_u32(off,val), find_and_replace(old,new), hexdump(off,n)\n\n"
    "# Example: unlock CFG lock byte\n"
    "hits = find_all(b'CFG Lock')\n"
    "for h in hits:\n"
    "    write_u8(h + 9, 0x00)\n"
    "    print(f'Patched CFG Lock at 0x{h:X}')\n"
)

class PatchScriptContext:
    def __init__(self,data): self._data=bytearray(data);self._log=[]
    def find(self,pat): return self._data.find(pat)
    def find_all(self,pat):
        r=[];off=0
        while True:
            idx=self._data.find(pat,off)
            if idx==-1: break
            r.append(idx);off=idx+1
        return r
    def write_u8(self,off,val): self._data[off]=val&0xFF;self._log.append(f"write_u8 @{off:#X}={val:#X}")
    def write_u32(self,off,val):
        struct.pack_into('<I',self._data,off,val);self._log.append(f"write_u32 @{off:#X}={val:#X}")
    def find_and_replace(self,old,new):
        cnt=0;d=bytes(self._data)
        while True:
            idx=d.find(old)
            if idx==-1: break
            d=d[:idx]+new+d[idx+len(old):];cnt+=1
        self._data=bytearray(d);self._log.append(f"replaced {len(old)}B pattern x{cnt}");return cnt
    def hexdump(self,off,n=64): return hex_dump(bytes(self._data),off,n)
    @property
    def result(self): return bytes(self._data)
    @property
    def log(self): return self._log

def run_patch_script(data,code):
    ctx=PatchScriptContext(data)
    globs={"data":ctx._data,"find":ctx.find,"find_all":ctx.find_all,
            "write_u8":ctx.write_u8,"write_u32":ctx.write_u32,
            "find_and_replace":ctx.find_and_replace,"hexdump":ctx.hexdump,"print":print}
    import io,contextlib
    out=io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code,'<script>','exec'),globs)
    return ctx.result,out.getvalue(),ctx.log

# ═══════════════════════════════════════════════════════════════════════════════
#  ONLINE DATABASE
# ═══════════════════════════════════════════════════════════════════════════════
ONLINE_SOURCES={
    "Intel Microcodes":"https://github.com/intel/Intel-Linux-Processor-Microcode-Data-Files/raw/main/releasenote.md",
    "UEFI GUID DB":"https://raw.githubusercontent.com/tianocore/edk2/master/BaseTools/Source/Python/UPT/Library/UniClassObject.py",
    "UEFITool DB":"https://raw.githubusercontent.com/LongSoft/UEFITool/master/common/guids.cpp",
}

KNOWN_CPU_IDS={
    "0x000906A4":"Alder Lake-P (12th Gen)","0x000806C1":"Tiger Lake-U (11th Gen)",
    "0x000806D1":"Tiger Lake-H (11th Gen)","0x000A0671":"Rocket Lake-S (11th Gen)",
    "0x000906ED":"Comet Lake-H (10th Gen)","0x000806EC":"Comet Lake-U (10th Gen)",
    "0x000806EA":"Whiskey Lake-U (8th Gen)","0x000506E3":"Skylake-H (6th Gen)",
    "0x00090672":"Alder Lake-HX (12th Gen)","0x000B0671":"Raptor Lake-P (13th Gen)",
    "0x000B06A2":"Raptor Lake-HX (13th Gen)","0x000A06A4":"Meteor Lake-P (14th Gen)",
}

def fetch_online_resource(name,url,timeout=10):
    try:
        req=_ureq.Request(url,headers={"User-Agent":"BIOSForge/3.1"})
        with _ureq.urlopen(req,timeout=timeout) as r:
            return r.read().decode('utf-8','replace')[:8192]
    except Exception as e: return f"[Error fetching {name}]: {e}"

# ═══════════════════════════════════════════════════════════════════════════════
#  OC & UNDERVOLTING ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
BRAND_EFI_PROFILES={
    "Lenovo ThinkPad":{"cfg_lock":0xDA,"overclocking_lock":0xDB,"power_limit":0xC8},
    "Lenovo IdeaPad": {"cfg_lock":0xDA,"overclocking_lock":0xDB,"power_limit":0xC8},
    "Dell XPS":       {"cfg_lock":0x3E,"overclocking_lock":0x3F,"power_limit":0x35},
    "Dell Alienware": {"cfg_lock":0x3E,"overclocking_lock":0x3F,"power_limit":0x35},
    "HP Spectre":     {"cfg_lock":0x43,"overclocking_lock":0x44,"power_limit":0x3A},
    "HP OMEN":        {"cfg_lock":0x43,"overclocking_lock":0x44,"power_limit":0x3A},
    "ASUS ROG":       {"cfg_lock":0x44,"overclocking_lock":0x45,"power_limit":0x3C},
    "ASUS ProArt":    {"cfg_lock":0x44,"overclocking_lock":0x45,"power_limit":0x3C},
    "Acer Predator":  {"cfg_lock":0x3C,"overclocking_lock":0x3D,"power_limit":0x30},
    "MSI Gaming":     {"cfg_lock":0x39,"overclocking_lock":0x3A,"power_limit":0x2F},
    "Gigabyte AORUS": {"cfg_lock":0x3B,"overclocking_lock":0x3C,"power_limit":0x31},
    "Razer Blade":    {"cfg_lock":0x55,"overclocking_lock":0x56,"power_limit":0x4A},
    "Framework":      {"cfg_lock":0x3A,"overclocking_lock":0x3B,"power_limit":0x30},
}

def encode_intel_voltage_offset(mv):
    clamped=max(-999,min(999,mv))
    raw=round(clamped/1000*2048)
    if raw<0: raw=raw+2048
    packed=((raw&0x7FF)<<21)|(1<<20)
    return packed

def decode_intel_voltage_offset(packed):
    raw=(packed>>21)&0x7FF
    if raw>=1024: raw-=2048
    return round(raw/2048*1000,1)

def build_intel_uv_command(domain,mv):
    raw=encode_intel_voltage_offset(mv)
    cmd=(domain<<40)|(raw<<32)|raw
    return f"wrmsr 0x150 0x{cmd:016X}"

def build_power_limit_msr(pl1w,pl2w,tau_sec=28,units_msr=0xA0E03):
    pwr_unit=1<<(units_msr&0xF)
    time_unit=1<<((units_msr>>16)&0xF)
    pl1=round(pl1w*pwr_unit);pl2=round(pl2w*pwr_unit)
    y=int(math.log2(max(tau_sec*time_unit,1)));z=min(3,(tau_sec*time_unit)//int(2**y)-4)
    tau_enc=(y&0x1F)|((z&3)<<5)
    return ((1<<63)|(pl2<<48)|(tau_enc<<32)|(1<<15)|pl1)

def encode_turbo_ratios(ratios):
    packed=0
    for i,r in enumerate(ratios[:8]): packed|=(r&0xFF)<<(i*8)
    return packed

def generate_grub_unlock_script(brand,cfg_val=0):
    prof=BRAND_EFI_PROFILES.get(brand,{})
    lines=["set default=0","set timeout=3",
           'menuentry "Unlock BIOS" {','  insmod usbms','  insmod fat']
    if "cfg_lock" in prof:
        lines.append(f"  setup_var {prof['cfg_lock']:#04x} {cfg_val:#04x}  # CFG Lock")
    if "overclocking_lock" in prof:
        lines.append(f"  setup_var {prof['overclocking_lock']:#04x} 0x00  # OC Lock")
    if "power_limit" in prof:
        lines.append(f"  # Power Limit offset: {prof['power_limit']:#04x}")
    lines+=["  echo 'Done — reboot now'","}"]
    return '\n'.join(lines)

# ═══════════════════════════════════════════════════════════════════════════════
#  WORKSPACE / BATCH
# ═══════════════════════════════════════════════════════════════════════════════
@dataclass
class PatchRecord:
    description:str=""; offset:int=0; original:bytes=b""; patched:bytes=b""; ts:str=""

@dataclass
class WorkspaceProject:
    name:str="Untitled"; bios_path:str=""; sha256_anchor:str=""
    patches:List[PatchRecord]=field(default_factory=list); notes:str=""
    created:str=""; modified:str=""

def save_project(proj,path):
    d={"name":proj.name,"bios_path":proj.bios_path,"sha256":proj.sha256_anchor,
        "notes":proj.notes,"created":proj.created,"modified":proj.modified,
        "patches":[{"desc":p.description,"offset":p.offset,
                    "orig":p.original.hex(),"patched":p.patched.hex(),"ts":p.ts}
                   for p in proj.patches]}
    with open(path,'w') as f: json.dump(d,f,indent=2)

def load_project(path):
    with open(path) as f: d=json.load(f)
    proj=WorkspaceProject(name=d.get("name",""),bios_path=d.get("bios_path",""),
                           sha256_anchor=d.get("sha256",""),notes=d.get("notes",""),
                           created=d.get("created",""),modified=d.get("modified",""))
    for p in d.get("patches",[]):
        proj.patches.append(PatchRecord(description=p["desc"],offset=p["offset"],
                                         original=bytes.fromhex(p["orig"]),
                                         patched=bytes.fromhex(p["patched"]),ts=p["ts"]))
    return proj

# ═══════════════════════════════════════════════════════════════════════════════
#  WORKER THREAD
# ═══════════════════════════════════════════════════════════════════════════════
class Worker(QThread):
    done=pyqtSignal(object); error=pyqtSignal(str); progress=pyqtSignal(int)
    def __init__(self,fn,*a,**kw): super().__init__(); self._fn=fn;self._a=a;self._kw=kw
    def run(self):
        try: self.done.emit(self._fn(*self._a,**self._kw))
        except Exception as e: self.error.emit(traceback.format_exc())

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 1 : FILE OPS ───────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class FileOpsTab(QWidget):
    bios_loaded=pyqtSignal(object)
    def __init__(self):
        super().__init__(); self._info=None; self._buf=b""
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  📁  BIOS File Operations"))
        # row1
        r1=QHBoxLayout()
        self._path=QLineEdit(); self._path.setPlaceholderText("BIOS file path…")
        btn_open=_btn("📂 Open"); btn_open.clicked.connect(self._open)
        btn_dump=_btn("💾 Dump (FPT)"); btn_dump.clicked.connect(self._dump)
        r1.addWidget(self._path,1); r1.addWidget(btn_open); r1.addWidget(btn_dump)
        L.addLayout(r1)
        # info
        gb=QGroupBox("Firmware Info")
        g=QGridLayout(gb)
        self._lbl={k:QLabel("—") for k in ["Family","Brand","Version","Date","Size","SHA256","Checksum","Regions"]}
        for i,(k,v) in enumerate(self._lbl.items()):
            g.addWidget(QLabel(k+":"),i//2,( i%2)*2); g.addWidget(v,i//2,(i%2)*2+1)
        L.addWidget(gb)
        # hex
        L.addWidget(section_label("  Hex Viewer"))
        hr=QHBoxLayout()
        self._hex_off=QSpinBox(); self._hex_off.setRange(0,0x7FFFFFFF); self._hex_off.setSingleStep(512)
        self._hex_len=QSpinBox(); self._hex_len.setRange(64,8192); self._hex_len.setValue(256)
        btn_hx=_btn("View"); btn_hx.clicked.connect(self._hview)
        hr.addWidget(QLabel("Offset:")); hr.addWidget(self._hex_off)
        hr.addWidget(QLabel("Length:")); hr.addWidget(self._hex_len)
        hr.addWidget(btn_hx); hr.addStretch()
        L.addLayout(hr)
        self._hout=QPlainTextEdit(); self._hout.setReadOnly(True); self._hout.setFont(mono_font(10))
        L.addWidget(self._hout,1)
        # flash
        L.addWidget(section_label("  ⚠ Flash / Write"))
        wr=QHBoxLayout()
        btn_sv=_btn("💾 Save Patched BIN"); btn_sv.clicked.connect(self._save)
        btn_fl=_btn("⚡ Flash to SPI (DANGER)"); btn_fl.setStyleSheet(f"color:{C_RED};font-weight:bold;")
        btn_fl.clicked.connect(self._flash)
        wr.addWidget(btn_sv); wr.addWidget(btn_fl); wr.addStretch()
        L.addLayout(wr)
        self._status=QLabel("No file loaded")
        self._status.setStyleSheet(f"color:{C_FG2};")
        L.addWidget(self._status)

    def _open(self):
        p,_=QFileDialog.getOpenFileName(self,"Open BIOS","","BIN Files (*.bin *.rom *.cap *.fd);;All Files (*)")
        if not p: return
        self._path.setText(p)
        self._status.setText("Parsing…")
        self._w=Worker(parse_bios_file,p)
        self._w.done.connect(self._loaded); self._w.error.connect(lambda e:QMessageBox.critical(self,"Error",e))
        self._w.start()

    def _loaded(self,info):
        self._info=info; self._buf=info.raw_data
        self._lbl["Family"].setText(info.firmware_family.value)
        self._lbl["Brand"].setText(info.oem_brand.value)
        self._lbl["Version"].setText(info.bios_version)
        self._lbl["Date"].setText(info.bios_date)
        self._lbl["Size"].setText(f"{info.file_size:,} bytes ({info.file_size/1024/1024:.2f} MB)")
        self._lbl["SHA256"].setText(info.sha256[:32]+"…")
        self._lbl["Checksum"].setText("✅ Valid" if info.checksum_valid else ("❌ Invalid" if info.checksum_valid is False else "N/A"))
        self._lbl["Regions"].setText(str(len(info.regions)))
        self._status.setText(f"✅ Loaded: {Path(info.file_path).name}")
        self.bios_loaded.emit(info)

    def _dump(self):
        cfg=QSettings("BIOSForge","v3"); fpt=cfg.value("fpt_path","fptw64.exe")
        out,_=QFileDialog.getSaveFileName(self,"Save Dump","bios_dump.bin","BIN (*.bin)")
        if not out: return
        try:
            r=subprocess.run([fpt,"-d",out,"-bios"],capture_output=True,timeout=60)
            QMessageBox.information(self,"Dump",r.stdout.decode()[:500] or "Done")
        except Exception as e: QMessageBox.critical(self,"Dump Error",str(e))

    def _hview(self):
        if not self._buf: return
        self._hout.setPlainText(hex_dump(self._buf,self._hex_off.value(),self._hex_len.value()))

    def _save(self):
        if not self._buf: return
        p,_=QFileDialog.getSaveFileName(self,"Save","patched.bin","BIN (*.bin)")
        if p: write_bios_file(p,self._buf);QMessageBox.information(self,"Saved",p)

    def _flash(self):
        if QMessageBox.warning(self,"DANGER","This WILL flash the SPI chip.\nWrong image = BRICK.\n\nContinue?",
                               QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes: return
        cfg=QSettings("BIOSForge","v3"); fpt=cfg.value("fpt_path","fptw64.exe")
        p=self._path.text()
        try:
            r=subprocess.run([fpt,"-f",p,"-bios"],capture_output=True,timeout=120)
            QMessageBox.information(self,"Flash",r.stdout.decode()[:500])
        except Exception as e: QMessageBox.critical(self,"Flash Error",str(e))

    def set_buffer(self,buf): self._buf=buf
    def get_buffer(self): return self._buf

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 2 : NVRAM VIEWER ───────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class NVRAMTab(QWidget):
    def __init__(self):
        super().__init__(); self._vars=[]
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🗄  UEFI NVRAM Variable Viewer"))
        top=QHBoxLayout()
        self._filt=QLineEdit(); self._filt.setPlaceholderText("Filter variables…")
        self._filt.textChanged.connect(self._filter)
        btn_scan=_btn("🔍 Scan NVRAM"); btn_scan.clicked.connect(self._scan)
        btn_exp=_btn("📤 Export CSV"); btn_exp.clicked.connect(self._export)
        top.addWidget(self._filt,1); top.addWidget(btn_scan); top.addWidget(btn_exp)
        L.addLayout(top)
        sp=QSplitter(Qt.Vertical)
        self._tree=QTreeWidget()
        self._tree.setHeaderLabels(["GUID / Variable","Attributes","Size","Offset"])
        self._tree.header().setSectionResizeMode(0,QHeaderView.Stretch)
        self._tree.setAlternatingRowColors(True)
        self._tree.itemClicked.connect(self._show_detail)
        sp.addWidget(self._tree)
        self._detail=QPlainTextEdit(); self._detail.setReadOnly(True); self._detail.setFont(mono_font(10))
        sp.addWidget(self._detail)
        sp.setSizes([400,200]); L.addWidget(sp,1)
        self._info=QLabel("No BIOS loaded"); L.addWidget(self._info)
        self._buf=b""

    def load_bios(self,info): self._buf=info.raw_data;self._scan()

    def _scan(self):
        if not self._buf: self._info.setText("Load a BIOS file first"); return
        self._info.setText("Scanning NVRAM…")
        self._w=Worker(parse_nvram_vars,self._buf)
        self._w.done.connect(self._populate)
        self._w.error.connect(lambda e: self._info.setText(f"Error: {e[:80]}"))
        self._w.start()

    def _populate(self,varlist):
        self._vars=varlist; self._tree.clear()
        by_guid={}
        for v in varlist:
            gname=f"{v.guid} ({v.guid_name})"
            if gname not in by_guid: by_guid[gname]=[]
            by_guid[gname].append(v)
        for gname,vlist in by_guid.items():
            root=QTreeWidgetItem([gname,"","",""]);root.setForeground(0,QColor(C_ACCENT))
            for v in vlist:
                it=QTreeWidgetItem([v.name,v.attr_str,str(len(v.data)),f"0x{v.offset:X}"])
                it.setData(0,Qt.UserRole,v); root.addChild(it)
            self._tree.addTopLevelItem(root); root.setExpanded(True)
        self._info.setText(f"Found {len(varlist)} variables in {len(by_guid)} namespaces")

    def _filter(self,txt):
        for i in range(self._tree.topLevelItemCount()):
            root=self._tree.topLevelItem(i)
            for j in range(root.childCount()):
                ch=root.child(j)
                ch.setHidden(txt.lower() not in ch.text(0).lower())

    def _show_detail(self,item):
        v=item.data(0,Qt.UserRole)
        if not v: return
        lines=[f"Name      : {v.name}",f"GUID      : {v.guid}",f"Known as  : {v.guid_name}",
               f"Attrs     : {v.attr_str}",f"Offset    : 0x{v.offset:X}",
               f"Size      : {len(v.data)} bytes","","Hex data:"]
        lines.append(hex_dump(v.data,0,min(len(v.data),256)))
        try: lines+=["","UTF-16 text:",v.data.decode('utf-16-le','replace')[:200]]
        except: pass
        self._detail.setPlainText('\n'.join(lines))

    def _export(self):
        if not self._vars: return
        p,_=QFileDialog.getSaveFileName(self,"Export CSV","nvram_vars.csv","CSV (*.csv)")
        if not p: return
        with open(p,'w') as f:
            f.write("GUID,Name,Attributes,Size,Offset,DataHex\n")
            for v in self._vars:
                f.write(f'"{v.guid}","{v.name}","{v.attr_str}",{len(v.data)},{v.offset},{v.data[:32].hex()}\n')
        QMessageBox.information(self,"Exported",p)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 3 : CFG LOCK ───────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class CFGLockTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""; self._brand=""
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🔒  CFG Lock Detection & Unlock"))
        top=QHBoxLayout()
        btn_det=_btn("🔍 Detect CFG Lock"); btn_det.clicked.connect(self._detect)
        btn_msr=_btn("📟 Read Live MSR 0xE2 (Admin)"); btn_msr.clicked.connect(self._msr)
        top.addWidget(btn_det); top.addWidget(btn_msr); top.addStretch()
        L.addLayout(top)
        self._badge=QLabel("Status: Not checked")
        self._badge.setStyleSheet(f"font-size:18px;font-weight:bold;padding:12px;")
        L.addWidget(self._badge)
        self._out=QPlainTextEdit(); self._out.setReadOnly(True); self._out.setFont(mono_font(10))
        L.addWidget(self._out,1)
        L.addWidget(section_label("  GRUB setup_var Script Generator"))
        gr=QHBoxLayout()
        self._brand_cb=QComboBox()
        for b in BRAND_EFI_PROFILES: self._brand_cb.addItem(b)
        self._lock_val=QSpinBox(); self._lock_val.setRange(0,1); self._lock_val.setValue(0)
        btn_grub=_btn("Generate GRUB Script"); btn_grub.clicked.connect(self._grub)
        btn_grub_sv=_btn("Save .cfg"); btn_grub_sv.clicked.connect(self._save_grub)
        gr.addWidget(QLabel("Brand:")); gr.addWidget(self._brand_cb)
        gr.addWidget(QLabel("CFG Lock value:")); gr.addWidget(self._lock_val)
        gr.addWidget(btn_grub); gr.addWidget(btn_grub_sv); gr.addStretch()
        L.addLayout(gr)
        self._grub_out=QPlainTextEdit(); self._grub_out.setFont(mono_font(10)); self._grub_out.setMaximumHeight(180)
        L.addWidget(self._grub_out)

    def load_bios(self,info): self._buf=info.raw_data;self._brand=info.oem_brand.value

    def _detect(self):
        if not self._buf: self._out.setPlainText("Load a BIOS file first"); return
        r=detect_cfg_lock(self._buf,self._brand)
        if r["found"]:
            locked=r["locked"]
            if locked is True: self._badge.setText("🔴  CFG LOCK: LOCKED"); self._badge.setStyleSheet(f"font-size:18px;font-weight:bold;padding:12px;color:{C_RED};")
            elif locked is False: self._badge.setText("🟢  CFG LOCK: UNLOCKED"); self._badge.setStyleSheet(f"font-size:18px;font-weight:bold;padding:12px;color:{C_GREEN};")
            else: self._badge.setText("🟡  CFG LOCK: PRESENT (unknown state)"); self._badge.setStyleSheet(f"font-size:18px;font-weight:bold;padding:12px;color:{C_YELLOW};")
        else:
            self._badge.setText("⚪  CFG LOCK: Not found in image"); self._badge.setStyleSheet(f"font-size:18px;font-weight:bold;padding:12px;color:{C_FG2};")
        lines=[f"Hits found : {r['found']}",f"Known offsets for {self._brand}: {r['known_offsets']}","","Matches:"]
        for h in r["hits"]: lines.append(f"  0x{h['offset']:08X}  [{h['pattern']}]  {h['hex']}")
        self._out.setPlainText('\n'.join(lines))

    def _msr(self):
        val=read_msr_e2()
        if val is None: self._out.setPlainText("Could not read MSR 0xE2 (need Admin + WinRing0x64.dll)"); return
        locked=bool(val&(1<<15))
        self._out.appendPlainText(f"\nLive MSR 0xE2 = 0x{val:016X}\nCFG Lock bit (bit 15): {'SET = LOCKED' if locked else 'CLEAR = UNLOCKED'}")

    def _grub(self):
        script=generate_grub_unlock_script(self._brand_cb.currentText(),self._lock_val.value())
        self._grub_out.setPlainText(script)

    def _save_grub(self):
        p,_=QFileDialog.getSaveFileName(self,"Save GRUB script","unlock_bios.cfg","CFG (*.cfg)")
        if p:
            with open(p,'w') as f: f.write(self._grub_out.toPlainText())
            QMessageBox.information(self,"Saved",p)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 4 : LOGO ───────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class LogoTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""; self._logos=[]; self._sel=None
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🖼  OEM Logo Extractor & Replacer"))
        top=QHBoxLayout()
        btn_sc=_btn("🔍 Scan Logos"); btn_sc.clicked.connect(self._scan)
        btn_ex=_btn("💾 Extract Selected"); btn_ex.clicked.connect(self._extract)
        btn_rep=_btn("🔄 Replace Selected"); btn_rep.clicked.connect(self._replace)
        btn_sv=_btn("💾 Save Patched BIN"); btn_sv.clicked.connect(self._save)
        top.addWidget(btn_sc); top.addWidget(btn_ex); top.addWidget(btn_rep); top.addWidget(btn_sv); top.addStretch()
        L.addLayout(top)
        sp=QSplitter()
        self._list=QListWidget(); self._list.currentRowChanged.connect(self._select)
        sp.addWidget(self._list)
        right=QWidget(); rl=QVBoxLayout(right)
        self._preview=QLabel("No logo selected"); self._preview.setAlignment(Qt.AlignCenter)
        self._preview.setMinimumSize(320,240)
        self._preview.setStyleSheet(f"background:{C_BG3};border:1px solid {C_BORDER};")
        self._info_lbl=QLabel()
        rl.addWidget(self._preview,1); rl.addWidget(self._info_lbl)
        sp.addWidget(right); sp.setSizes([200,400]); L.addWidget(sp,1)
        self._status=QLabel(""); L.addWidget(self._status)

    def load_bios(self,info): self._buf=info.raw_data

    def _scan(self):
        if not self._buf: return
        self._logos=extract_logos(self._buf)
        self._list.clear()
        for i,l in enumerate(self._logos):
            self._list.addItem(f"Logo {i+1}: {l.fmt} @ 0x{l.offset:X} ({l.size:,}B)")
        self._status.setText(f"Found {len(self._logos)} logo(s)")

    def _select(self,idx):
        if idx<0 or idx>=len(self._logos): return
        self._sel=self._logos[idx]
        px=QPixmap(); ok=px.loadFromData(self._sel.data)
        if ok: self._preview.setPixmap(px.scaled(320,240,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        else: self._preview.setText(f"[{self._sel.fmt} – preview n/a]")
        self._info_lbl.setText(f"Format: {self._sel.fmt}  Offset: 0x{self._sel.offset:X}  Size: {self._sel.size:,} bytes")

    def _extract(self):
        if not self._sel: return
        p,_=QFileDialog.getSaveFileName(self,"Extract Logo",f"logo.{self._sel.fmt.lower()}",
                                         f"{self._sel.fmt} (*.{self._sel.fmt.lower()})")
        if p:
            with open(p,'wb') as f: f.write(self._sel.data)
            QMessageBox.information(self,"Extracted",p)

    def _replace(self):
        if not self._sel or not self._buf: return
        p,_=QFileDialog.getOpenFileName(self,"New Logo","","Images (*.bmp *.jpg *.jpeg *.png)")
        if not p: return
        with open(p,'rb') as f: nb=f.read()
        try:
            self._buf=replace_logo(self._buf,self._sel,nb)
            QMessageBox.information(self,"Replaced",f"Logo replaced ({len(nb):,} bytes)")
        except ValueError as e: QMessageBox.critical(self,"Error",str(e))

    def _save(self):
        if not self._buf: return
        p,_=QFileDialog.getSaveFileName(self,"Save","patched_logo.bin","BIN (*.bin)")
        if p: write_bios_file(p,self._buf);QMessageBox.information(self,"Saved",p)

    def get_buffer(self): return self._buf

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 5 : FLASH DESCRIPTOR ───────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class IFDTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""; self._ifd=None
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🗺  Intel Flash Descriptor Editor"))
        top=QHBoxLayout()
        btn_p=_btn("🔍 Parse IFD"); btn_p.clicked.connect(self._parse)
        btn_u=_btn("🔓 Unlock Host Full Access"); btn_u.clicked.connect(self._unlock)
        btn_s=_btn("💾 Save"); btn_s.clicked.connect(self._save)
        top.addWidget(btn_p); top.addWidget(btn_u); top.addWidget(btn_s); top.addStretch()
        L.addLayout(top)
        sp=QSplitter()
        self._reg_tbl=QTableWidget(0,5)
        self._reg_tbl.setHorizontalHeaderLabels(["Region","Present","Base","Limit","Size"])
        self._reg_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        sp.addWidget(self._reg_tbl)
        self._mst_tbl=QTableWidget(0,3)
        self._mst_tbl.setHorizontalHeaderLabels(["Master","Read Access","Write Access"])
        self._mst_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        sp.addWidget(self._mst_tbl)
        L.addWidget(sp,1)
        self._out=QPlainTextEdit(); self._out.setReadOnly(True); self._out.setFont(mono_font(10))
        self._out.setMaximumHeight(120)
        L.addWidget(self._out)

    def load_bios(self,info): self._buf=info.raw_data

    def _parse(self):
        if not self._buf: return
        self._ifd=parse_ifd(self._buf)
        if not self._ifd: self._out.setPlainText("No Intel Flash Descriptor found"); return
        r=self._ifd
        self._reg_tbl.setRowCount(len(r["regions"]))
        for i,reg in enumerate(r["regions"]):
            self._reg_tbl.setItem(i,0,QTableWidgetItem(reg.name))
            self._reg_tbl.setItem(i,1,QTableWidgetItem("✅" if reg.present else "—"))
            self._reg_tbl.setItem(i,2,QTableWidgetItem(f"0x{reg.base:08X}" if reg.present else "—"))
            self._reg_tbl.setItem(i,3,QTableWidgetItem(f"0x{reg.limit:08X}" if reg.present else "—"))
            self._reg_tbl.setItem(i,4,QTableWidgetItem(f"{reg.size:,}" if reg.present else "—"))
        self._mst_tbl.setRowCount(len(r["masters"]))
        for i,m in enumerate(r["masters"]):
            self._mst_tbl.setItem(i,0,QTableWidgetItem(m["name"]))
            self._mst_tbl.setItem(i,1,QTableWidgetItem(f"0x{m['read_access']:03X}"))
            self._mst_tbl.setItem(i,2,QTableWidgetItem(f"0x{m['write_access']:03X}"))
        self._out.setPlainText(f"IFD found at offset 0x{r['ifd_offset']:X}\n"
                                f"{len(r['regions'])} regions, {len(r['masters'])} masters")

    def _unlock(self):
        if not self._buf: return
        try:
            self._buf=unlock_ifd_host_access(self._buf)
            self._out.appendPlainText("✅ Host full access unlocked in buffer (save to apply)")
        except ValueError as e: self._out.appendPlainText(f"❌ {e}")

    def _save(self):
        if not self._buf: return
        p,_=QFileDialog.getSaveFileName(self,"Save","patched_ifd.bin","BIN (*.bin)")
        if p: write_bios_file(p,self._buf);QMessageBox.information(self,"Saved",p)

    def get_buffer(self): return self._buf

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 6 : BOOT GUARD / ACM ───────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class BGTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🛡  Boot Guard & ACM Analysis"))
        btn_an=_btn("🔍 Analyse"); btn_an.clicked.connect(self._go)
        L.addWidget(btn_an)
        self._profile=QLabel("Profile: —")
        self._profile.setStyleSheet(f"font-size:15px;font-weight:bold;padding:8px;")
        L.addWidget(self._profile)
        self._tbl=QTableWidget(0,4)
        self._tbl.setHorizontalHeaderLabels(["Type","Type Name","Address","Size"])
        self._tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        L.addWidget(self._tbl,1)
        self._out=QPlainTextEdit(); self._out.setReadOnly(True); self._out.setFont(mono_font(10))
        self._out.setMaximumHeight(120)
        L.addWidget(self._out)

    def load_bios(self,info): self._buf=info.raw_data

    def _go(self):
        if not self._buf: self._out.setPlainText("Load a BIOS first"); return
        bg=parse_fit_and_bootguard(self._buf)
        color=C_RED if bg.has_acm and bg.has_km and bg.has_bpm else C_GREEN
        self._profile.setText(f"Profile: {bg.profile}")
        self._profile.setStyleSheet(f"font-size:15px;font-weight:bold;padding:8px;color:{color};")
        self._tbl.setRowCount(len(bg.entries))
        for i,e in enumerate(bg.entries):
            self._tbl.setItem(i,0,QTableWidgetItem(f"0x{e.fit_type:02X}"))
            self._tbl.setItem(i,1,QTableWidgetItem(e.type_name))
            self._tbl.setItem(i,2,QTableWidgetItem(f"0x{e.address:016X}"))
            self._tbl.setItem(i,3,QTableWidgetItem(str(e.size)))
        info=[f"FIT present   : {bg.fit_present}  (offset 0x{bg.fit_offset:X})",
              f"ACM present   : {bg.has_acm}",f"Key Manifest  : {bg.has_km}",
              f"Boot Policy   : {bg.has_bpm}",f"Capsule       : {bg.capsule_present}",
              f"FIT entries   : {len(bg.entries)}"]
        if bg.has_acm and bg.has_km and bg.has_bpm:
            info.append("⚠ Boot Guard is ACTIVE — flashing without a signed image will BRICK this device.")
        self._out.setPlainText('\n'.join(info))

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 7 : DISASSEMBLER ───────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class DisasmTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🔬  UEFI Module Disassembler"))
        top=QHBoxLayout()
        btn_scan=_btn("🔍 Scan PE/MZ Modules"); btn_scan.clicked.connect(self._scan)
        self._off=QLineEdit("0"); self._off.setFixedWidth(120); self._off.setPlaceholderText("Hex offset")
        self._cnt=QSpinBox(); self._cnt.setRange(8,512); self._cnt.setValue(64)
        btn_dis=_btn("⚙ Disassemble"); btn_dis.clicked.connect(self._disasm)
        top.addWidget(btn_scan); top.addWidget(QLabel("Offset:")); top.addWidget(self._off)
        top.addWidget(QLabel("Lines:")); top.addWidget(self._cnt); top.addWidget(btn_dis); top.addStretch()
        L.addLayout(top)
        sp=QSplitter()
        self._mod_list=QListWidget(); self._mod_list.currentRowChanged.connect(self._sel_mod)
        sp.addWidget(self._mod_list)
        self._dis_out=QPlainTextEdit(); self._dis_out.setReadOnly(True); self._dis_out.setFont(mono_font(10))
        sp.addWidget(self._dis_out); sp.setSizes([200,600])
        L.addWidget(sp,1)
        self._modules=[]

    def load_bios(self,info): self._buf=info.raw_data

    def _scan(self):
        if not self._buf: return
        self._modules=scan_uefi_modules(self._buf)
        self._mod_list.clear()
        for m in self._modules:
            self._mod_list.addItem(f"PE @ 0x{m['offset']:08X} (PE+0x{m['pe_offset']:X})")
        self._dis_out.setPlainText(f"Found {len(self._modules)} PE/MZ modules")

    def _sel_mod(self,idx):
        if 0<=idx<len(self._modules):
            self._off.setText(hex(self._modules[idx]['offset']))

    def _disasm(self):
        if not self._buf: return
        try: off=int(self._off.text(),16)
        except: off=0
        lines=disassemble_chunk(self._buf,off,self._cnt.value())
        text='\n'.join(f"0x{l.offset:08X}  {l.bytes_hex:<18} {l.mnemonic:<20} {l.operands}" for l in lines)
        self._dis_out.setPlainText(text)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 8 : SCRIPT IDE ─────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class PythonHighlighter(QSyntaxHighlighter):
    def __init__(self,doc):
        super().__init__(doc)
        self._rules=[]
        kw_fmt=QTextCharFormat(); kw_fmt.setForeground(QColor(C_ACCENT)); kw_fmt.setFontWeight(700)
        for kw in ['def','return','if','else','for','while','import','from','in','not','and','or','True','False','None','print','try','except']:
            self._rules.append((re.compile(rf'\b{kw}\b'),kw_fmt))
        str_fmt=QTextCharFormat(); str_fmt.setForeground(QColor(C_GREEN))
        self._rules.append((re.compile(r'b?"[^"]*"|b?\'[^\']*\''),str_fmt))
        cmt_fmt=QTextCharFormat(); cmt_fmt.setForeground(QColor(C_FG2)); cmt_fmt.setFontItalic(True)
        self._rules.append((re.compile(r'#.*'),cmt_fmt))
        hex_fmt=QTextCharFormat(); hex_fmt.setForeground(QColor(C_ORANGE))
        self._rules.append((re.compile(r'0x[0-9A-Fa-f]+'),hex_fmt))
    def highlightBlock(self,txt):
        for pat,fmt in self._rules:
            for m in pat.finditer(txt): self.setFormat(m.start(),m.end()-m.start(),fmt)

class ScriptTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  ⚙  Patch Script IDE (Python)"))
        top=QHBoxLayout()
        btn_run=_btn("▶ Run Script"); btn_run.clicked.connect(self._run)
        btn_load=_btn("📂 Load"); btn_load.clicked.connect(self._load)
        btn_save=_btn("💾 Save"); btn_save.clicked.connect(self._save_script)
        btn_tpl=_btn("📋 Template"); btn_tpl.clicked.connect(self._template)
        btn_sv_bin=_btn("💾 Save Patched BIN"); btn_sv_bin.clicked.connect(self._save_bin)
        top.addWidget(btn_run); top.addWidget(btn_load); top.addWidget(btn_save)
        top.addWidget(btn_tpl); top.addWidget(btn_sv_bin); top.addStretch()
        L.addLayout(top)
        sp=QSplitter(Qt.Vertical)
        self._editor=QPlainTextEdit(); self._editor.setFont(mono_font(11))
        PythonHighlighter(self._editor.document())
        self._editor.setPlainText(SCRIPT_TEMPLATE)
        sp.addWidget(self._editor)
        self._console=QPlainTextEdit(); self._console.setReadOnly(True)
        self._console.setFont(mono_font(10)); self._console.setMaximumHeight(200)
        sp.addWidget(self._console); sp.setSizes([400,200]); L.addWidget(sp,1)
        self._patched=b""

    def load_bios(self,info): self._buf=info.raw_data

    def _run(self):
        if not self._buf: self._console.setPlainText("Load a BIOS first"); return
        code=self._editor.toPlainText()
        self._console.setPlainText("Running…")
        try:
            res,out,log=run_patch_script(self._buf,code)
            self._patched=res
            self._console.setPlainText(f"=== Output ===\n{out}\n=== Log ===\n"
                                        +'\n'.join(log)+f"\n=== Done ({len(res):,} bytes result) ===")
        except Exception as e: self._console.setPlainText(f"ERROR:\n{traceback.format_exc()}")

    def _load(self):
        p,_=QFileDialog.getOpenFileName(self,"Load Script","","Python (*.py);;All (*)")
        if p:
            with open(p) as f: self._editor.setPlainText(f.read())

    def _save_script(self):
        p,_=QFileDialog.getSaveFileName(self,"Save Script","patch.py","Python (*.py)")
        if p:
            with open(p,'w') as f: f.write(self._editor.toPlainText())

    def _template(self): self._editor.setPlainText(SCRIPT_TEMPLATE)

    def _save_bin(self):
        if not self._patched: QMessageBox.warning(self,"No result","Run the script first"); return
        p,_=QFileDialog.getSaveFileName(self,"Save","patched_script.bin","BIN (*.bin)")
        if p: write_bios_file(p,self._patched);QMessageBox.information(self,"Saved",p)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 9 : DATABASE ───────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class DatabaseTab(QWidget):
    def __init__(self):
        super().__init__()
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🌐  Online Database & Updates"))
        gr=QGroupBox("Download from Online Sources")
        gL=QVBoxLayout(gr)
        for name,url in ONLINE_SOURCES.items():
            row=QHBoxLayout()
            row.addWidget(QLabel(name))
            btn=_btn("⬇ Fetch")
            btn.clicked.connect(lambda _,n=name,u=url: self._fetch(n,u))
            row.addWidget(btn); row.addStretch()
            gL.addLayout(row)
        L.addWidget(gr)
        L.addWidget(section_label("  Built-in CPU ID Database"))
        self._cpu_tbl=QTableWidget(len(KNOWN_CPU_IDS),2)
        self._cpu_tbl.setHorizontalHeaderLabels(["CPU ID","Description"])
        self._cpu_tbl.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        for i,(cid,desc) in enumerate(KNOWN_CPU_IDS.items()):
            self._cpu_tbl.setItem(i,0,QTableWidgetItem(cid))
            self._cpu_tbl.setItem(i,1,QTableWidgetItem(desc))
        L.addWidget(self._cpu_tbl)
        L.addWidget(section_label("  Fetched Content"))
        self._out=QPlainTextEdit(); self._out.setReadOnly(True); self._out.setFont(mono_font(10))
        L.addWidget(self._out,1)

    def _fetch(self,name,url):
        self._out.setPlainText(f"Fetching {name}…")
        self._w=Worker(fetch_online_resource,name,url)
        self._w.done.connect(lambda t: self._out.setPlainText(f"=== {name} ===\n{t}"))
        self._w.error.connect(lambda e: self._out.setPlainText(f"Error: {e}"))
        self._w.start()

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 10 : STRING EDITOR ─────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class StringEditorTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""; self._strings=[]; self._patches={}
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🔤  BIOS String Editor"))
        top=QHBoxLayout()
        self._minlen=QSpinBox(); self._minlen.setRange(3,64); self._minlen.setValue(5)
        btn_scan=_btn("🔍 Scan Strings"); btn_scan.clicked.connect(self._scan)
        self._filt=QLineEdit(); self._filt.setPlaceholderText("Filter…"); self._filt.textChanged.connect(self._filter)
        btn_sv=_btn("💾 Save Patched BIN"); btn_sv.clicked.connect(self._save)
        top.addWidget(QLabel("Min length:")); top.addWidget(self._minlen)
        top.addWidget(btn_scan); top.addWidget(self._filt,1); top.addWidget(btn_sv)
        L.addLayout(top)
        sp=QSplitter()
        self._tbl=QTableWidget(0,3)
        self._tbl.setHorizontalHeaderLabels(["Offset","Length","String"])
        self._tbl.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        self._tbl.setAlternatingRowColors(True)
        self._tbl.itemDoubleClicked.connect(self._edit)
        sp.addWidget(self._tbl)
        ep=QWidget(); el=QVBoxLayout(ep)
        el.addWidget(section_label("  Edit String"))
        self._orig_lbl=QLabel("Original: —"); el.addWidget(self._orig_lbl)
        self._edit_box=QLineEdit(); el.addWidget(self._edit_box)
        self._len_lbl=QLabel("Max bytes: —"); el.addWidget(self._len_lbl)
        btn_q=_btn("✅ Queue Patch"); btn_q.clicked.connect(self._queue)
        el.addWidget(btn_q)
        self._patch_list=QListWidget(); el.addWidget(self._patch_list,1)
        btn_clr=_btn("🗑 Clear Queue"); btn_clr.clicked.connect(self._patch_list.clear)
        el.addWidget(btn_clr)
        sp.addWidget(ep); sp.setSizes([600,300]); L.addWidget(sp,1)
        self._status=QLabel(""); L.addWidget(self._status)
        self._cur_offset=0; self._cur_len=0

    def load_bios(self,info): self._buf=bytearray(info.raw_data)

    def _scan(self):
        if not self._buf: return
        self._strings=extract_strings(bytes(self._buf),self._minlen.value())
        self._populate(self._strings)
        self._status.setText(f"Found {len(self._strings):,} strings")

    def _populate(self,strings):
        self._tbl.setRowCount(len(strings))
        for i,(off,s) in enumerate(strings):
            self._tbl.setItem(i,0,QTableWidgetItem(f"0x{off:08X}"))
            self._tbl.setItem(i,1,QTableWidgetItem(str(len(s))))
            self._tbl.setItem(i,2,QTableWidgetItem(s))

    def _filter(self,txt):
        for i in range(self._tbl.rowCount()):
            s=self._tbl.item(i,2)
            self._tbl.setRowHidden(i, txt.lower() not in (s.text().lower() if s else ""))

    def _edit(self,item):
        row=item.row()
        off_item=self._tbl.item(row,0); s_item=self._tbl.item(row,2)
        if not off_item or not s_item: return
        self._cur_offset=int(off_item.text(),16); self._cur_len=int(self._tbl.item(row,1).text())
        self._orig_lbl.setText(f"Original: {s_item.text()}")
        self._edit_box.setText(s_item.text())
        self._len_lbl.setText(f"Max bytes: {self._cur_len}")

    def _queue(self):
        new=self._edit_box.text()
        if len(new)>self._cur_len:
            QMessageBox.warning(self,"Too long",f"Max {self._cur_len} chars"); return
        padded=(new+'\x00'*(self._cur_len-len(new))).encode('ascii','replace')
        self._patches[self._cur_offset]=(padded,self._cur_len)
        self._patch_list.addItem(f"0x{self._cur_offset:X}: {new[:40]}")

    def _save(self):
        if not self._buf: return
        buf=bytearray(self._buf)
        for off,(data,maxlen) in self._patches.items():
            buf[off:off+maxlen]=data
        p,_=QFileDialog.getSaveFileName(self,"Save","patched_strings.bin","BIN (*.bin)")
        if p: write_bios_file(p,bytes(buf));QMessageBox.information(self,"Saved",p)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 11 : PATCH STUDIO ──────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class PatchStudioTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""; self._orig=b""
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🩹  Patch Studio"))
        tabs=QTabWidget()
        # ── Find/Replace
        fr=QWidget(); fl=QVBoxLayout(fr)
        r1=QHBoxLayout()
        self._fr_find=QLineEdit(); self._fr_find.setPlaceholderText("Hex bytes e.g. 01 02 03")
        self._fr_rep=QLineEdit(); self._fr_rep.setPlaceholderText("Replace bytes")
        r1.addWidget(QLabel("Find:")); r1.addWidget(self._fr_find,1)
        r1.addWidget(QLabel("→")); r1.addWidget(self._fr_rep,1)
        fl.addLayout(r1)
        r2=QHBoxLayout()
        btn_fra=_btn("Replace All"); btn_fra.clicked.connect(self._fr_all)
        btn_fr1=_btn("Replace First"); btn_fr1.clicked.connect(self._fr_first)
        r2.addWidget(btn_fra); r2.addWidget(btn_fr1); r2.addStretch()
        fl.addLayout(r2)
        self._fr_out=QPlainTextEdit(); self._fr_out.setReadOnly(True); self._fr_out.setFont(mono_font(10))
        fl.addWidget(self._fr_out,1); tabs.addTab(fr,"🔍 Hex Find/Replace")
        # ── Byte Patch
        bp=QWidget(); bl=QVBoxLayout(bp)
        bpr=QHBoxLayout()
        self._bp_off=QLineEdit(); self._bp_off.setPlaceholderText("Hex offset")
        self._bp_bytes=QLineEdit(); self._bp_bytes.setPlaceholderText("Hex bytes e.g. 00 01 FF")
        bpr.addWidget(QLabel("Offset:")); bpr.addWidget(self._bp_off)
        bpr.addWidget(QLabel("Bytes:")); bpr.addWidget(self._bp_bytes,1)
        bl.addLayout(bpr)
        btn_bpa=_btn("Apply Patch"); btn_bpa.clicked.connect(self._bp_apply)
        bl.addWidget(btn_bpa)
        self._bp_ctx=QPlainTextEdit(); self._bp_ctx.setReadOnly(True); self._bp_ctx.setFont(mono_font(10))
        bl.addWidget(self._bp_ctx,1); tabs.addTab(bp,"🔧 Byte Patch")
        # ── Diff
        dw=QWidget(); dl=QVBoxLayout(dw)
        dr=QHBoxLayout()
        btn_load_orig=_btn("📂 Load Original"); btn_load_orig.clicked.connect(self._load_orig)
        btn_diff=_btn("🔎 Diff vs Current"); btn_diff.clicked.connect(self._diff)
        btn_exp_diff=_btn("📤 Export Diff"); btn_exp_diff.clicked.connect(self._export_diff)
        dr.addWidget(btn_load_orig); dr.addWidget(btn_diff); dr.addWidget(btn_exp_diff); dr.addStretch()
        dl.addLayout(dr)
        self._diff_out=QPlainTextEdit(); self._diff_out.setReadOnly(True); self._diff_out.setFont(mono_font(10))
        dl.addWidget(self._diff_out,1); tabs.addTab(dw,"📊 Diff Viewer")
        # ── Save
        sv=QWidget(); svl=QVBoxLayout(sv)
        btn_undo=_btn("↩ Revert to Original"); btn_undo.clicked.connect(self._revert)
        btn_save=_btn("💾 Save Patched BIN"); btn_save.clicked.connect(self._save)
        svl.addWidget(btn_undo); svl.addWidget(btn_save); svl.addStretch()
        tabs.addTab(sv,"💾 Save")
        L.addWidget(tabs,1)

    def load_bios(self,info): self._buf=info.raw_data; self._orig=info.raw_data

    def _hex_str_to_bytes(self,s):
        return bytes(int(x,16) for x in s.strip().split())

    def _fr_all(self):
        if not self._buf: return
        try:
            find=self._hex_str_to_bytes(self._fr_find.text())
            rep=self._hex_str_to_bytes(self._fr_rep.text())
            cnt=self._buf.count(find); self._buf=self._buf.replace(find,rep)
            self._fr_out.setPlainText(f"Replaced {cnt} occurrence(s)")
        except Exception as e: self._fr_out.setPlainText(f"Error: {e}")

    def _fr_first(self):
        if not self._buf: return
        try:
            find=self._hex_str_to_bytes(self._fr_find.text())
            rep=self._hex_str_to_bytes(self._fr_rep.text())
            idx=self._buf.find(find)
            if idx==-1: self._fr_out.setPlainText("Pattern not found"); return
            self._buf=self._buf[:idx]+rep+self._buf[idx+len(find):]
            self._fr_out.setPlainText(f"Replaced at 0x{idx:X}")
        except Exception as e: self._fr_out.setPlainText(f"Error: {e}")

    def _bp_apply(self):
        if not self._buf: return
        try:
            off=int(self._bp_off.text(),16)
            nb=self._hex_str_to_bytes(self._bp_bytes.text())
            self._buf=patch_bytes(self._buf,off,nb)
            ctx=hex_dump(self._buf,max(0,off-16),64)
            self._bp_ctx.setPlainText(f"Patched {len(nb)} bytes at 0x{off:X}\n\n{ctx}")
        except Exception as e: self._bp_ctx.setPlainText(f"Error: {e}")

    def _load_orig(self):
        p,_=QFileDialog.getOpenFileName(self,"Load Original","","BIN (*.bin *.rom);;All (*)")
        if p:
            with open(p,'rb') as f: self._orig=f.read()
            self._diff_out.setPlainText(f"Original loaded: {p} ({len(self._orig):,} bytes)")

    def _diff(self):
        if not self._orig or not self._buf: return
        lines=[];diffs=0
        for i,(a,b) in enumerate(zip(self._orig,self._buf)):
            if a!=b:
                lines.append(f"0x{i:08X}  orig={a:02X}  new={b:02X}"); diffs+=1
                if diffs>=2000: lines.append("…(truncated at 2000 diffs)"); break
        self._diff_out.setPlainText(f"{diffs} byte differences\n\n"+'\n'.join(lines))

    def _export_diff(self):
        p,_=QFileDialog.getSaveFileName(self,"Export Diff","diff.txt","TXT (*.txt)")
        if p:
            with open(p,'w') as f: f.write(self._diff_out.toPlainText())
            QMessageBox.information(self,"Saved",p)

    def _revert(self): self._buf=self._orig;QMessageBox.information(self,"Reverted","Reverted to original")

    def _save(self):
        if not self._buf: return
        p,_=QFileDialog.getSaveFileName(self,"Save","patched.bin","BIN (*.bin)")
        if p: write_bios_file(p,self._buf);QMessageBox.information(self,"Saved",p)

    def get_buffer(self): return self._buf

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 12 : BATCH ─────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class BatchTab(QWidget):
    def __init__(self):
        super().__init__()
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  📦  Batch Processing"))
        top=QHBoxLayout()
        btn_add=_btn("➕ Add BINs"); btn_add.clicked.connect(self._add)
        btn_clr=_btn("🗑 Clear"); btn_clr.clicked.connect(self._clear)
        btn_run=_btn("▶ Run Script on All"); btn_run.clicked.connect(self._run)
        top.addWidget(btn_add); top.addWidget(btn_clr); top.addWidget(btn_run); top.addStretch()
        L.addLayout(top)
        self._file_list=QListWidget(); L.addWidget(self._file_list)
        L.addWidget(QLabel("Script to apply:"))
        self._script_box=QPlainTextEdit(); self._script_box.setFont(mono_font(10))
        self._script_box.setPlainText(SCRIPT_TEMPLATE); L.addWidget(self._script_box)
        self._prog=QProgressBar(); L.addWidget(self._prog)
        self._out=QPlainTextEdit(); self._out.setReadOnly(True); self._out.setFont(mono_font(10))
        self._out.setMaximumHeight(120); L.addWidget(self._out)

    def _add(self):
        files,_=QFileDialog.getOpenFileNames(self,"Add BIOS Files","","BIN Files (*.bin *.rom *.cap);;All (*)")
        for f in files: self._file_list.addItem(f)

    def _clear(self): self._file_list.clear()

    def _run(self):
        n=self._file_list.count()
        if n==0: return
        code=self._script_box.toPlainText()
        self._prog.setMaximum(n); self._prog.setValue(0)
        out_lines=[]
        for i in range(n):
            p=self._file_list.item(i).text()
            try:
                with open(p,'rb') as f: data=f.read()
                result,stdout,log=run_patch_script(data,code)
                out_p=p.replace('.bin','_patched.bin').replace('.rom','_patched.rom')
                write_bios_file(out_p,result)
                out_lines.append(f"✅ {Path(p).name} → {Path(out_p).name} ({len(log)} ops)")
            except Exception as e: out_lines.append(f"❌ {Path(p).name}: {e}")
            self._prog.setValue(i+1)
        self._out.setPlainText('\n'.join(out_lines))

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 13 : WORKSPACE ─────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class WorkspaceTab(QWidget):
    def __init__(self):
        super().__init__(); self._proj=WorkspaceProject()
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  📁  Workspace & Project Manager"))
        top=QHBoxLayout()
        btn_new=_btn("🆕 New Project"); btn_new.clicked.connect(self._new)
        btn_open=_btn("📂 Open .bfproj"); btn_open.clicked.connect(self._open)
        btn_save=_btn("💾 Save Project"); btn_save.clicked.connect(self._save)
        top.addWidget(btn_new); top.addWidget(btn_open); top.addWidget(btn_save); top.addStretch()
        L.addLayout(top)
        gb=QGroupBox("Project Info")
        gl=QGridLayout(gb)
        gl.addWidget(QLabel("Name:"),0,0); self._pname=QLineEdit(); gl.addWidget(self._pname,0,1)
        gl.addWidget(QLabel("BIOS Path:"),1,0); self._ppath=QLabel("—"); gl.addWidget(self._ppath,1,1)
        gl.addWidget(QLabel("SHA-256:"),2,0); self._psha=QLabel("—"); gl.addWidget(self._psha,2,1)
        L.addWidget(gb)
        L.addWidget(QLabel("Notes:"))
        self._notes=QTextEdit(); L.addWidget(self._notes)
        L.addWidget(section_label("  Patch History"))
        self._hist=QListWidget(); L.addWidget(self._hist,1)

    def load_bios(self,info):
        self._proj.bios_path=info.file_path; self._proj.sha256_anchor=info.sha256
        self._proj.modified=time.strftime("%Y-%m-%d %H:%M:%S")
        self._ppath.setText(info.file_path); self._psha.setText(info.sha256[:32]+"…")

    def _new(self):
        self._proj=WorkspaceProject(created=time.strftime("%Y-%m-%d %H:%M:%S"))
        self._pname.clear(); self._notes.clear(); self._hist.clear()

    def _open(self):
        p,_=QFileDialog.getOpenFileName(self,"Open Project","","BFProj (*.bfproj);;JSON (*.json)")
        if p:
            self._proj=load_project(p)
            self._pname.setText(self._proj.name); self._notes.setPlainText(self._proj.notes)
            self._ppath.setText(self._proj.bios_path); self._psha.setText(self._proj.sha256_anchor[:32]+"…")
            self._hist.clear()
            for p2 in self._proj.patches: self._hist.addItem(f"{p2.ts}  {p2.description}")

    def _save(self):
        self._proj.name=self._pname.text(); self._proj.notes=self._notes.toPlainText()
        self._proj.modified=time.strftime("%Y-%m-%d %H:%M:%S")
        p,_=QFileDialog.getSaveFileName(self,"Save Project","project.bfproj","BFProj (*.bfproj)")
        if p: save_project(self._proj,p);QMessageBox.information(self,"Saved",p)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 14 : INTEGRITY ─────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class IntegrityTab(QWidget):
    def __init__(self):
        super().__init__(); self._buf=b""
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🔐  Firmware Integrity Report"))
        top=QHBoxLayout()
        btn_chk=_btn("🔍 Run Integrity Check"); btn_chk.clicked.connect(self._check)
        btn_exp=_btn("📤 Export Report"); btn_exp.clicked.connect(self._export)
        top.addWidget(btn_chk); top.addWidget(btn_exp); top.addStretch()
        L.addLayout(top)
        self._score=QLabel("Score: —")
        self._score.setStyleSheet(f"font-size:22px;font-weight:bold;padding:12px;")
        L.addWidget(self._score)
        self._out=QPlainTextEdit(); self._out.setReadOnly(True); self._out.setFont(mono_font(10))
        L.addWidget(self._out,1)

    def load_bios(self,info): self._buf=info.raw_data

    def _check(self):
        if not self._buf: return
        r=verify_firmware_integrity(self._buf)
        sc=r["score"]
        color=C_GREEN if sc>=80 else (C_ORANGE if sc>=50 else C_RED)
        self._score.setText(f"Integrity Score: {sc}/100")
        self._score.setStyleSheet(f"font-size:22px;font-weight:bold;padding:12px;color:{color};")
        lines=[f"File size     : {r['size']:,} bytes",
               f"Size OK       : {'✅' if r['size_ok'] else '⚠'}",
               f"SHA-256       : {r['sha256']}",
               f"SHA-1         : {r['sha1']}",
               f"MD5           : {r['md5']}",
               f"IFD present   : {'✅' if r['ifd_present'] else '❌'}",
               f"FIT present   : {'✅' if r['fit_present'] else '❌'}",
               f"FV volumes    : {r['fvh_count']}",
               "","Issues:"]
        for iss in r["issues"]: lines.append(f"  ⚠ {iss}")
        if not r["issues"]: lines.append("  ✅ No issues found")
        self._out.setPlainText('\n'.join(lines))
        self._r=r

    def _export(self):
        if not hasattr(self,'_r'): return
        p,_=QFileDialog.getSaveFileName(self,"Export Report","integrity_report.txt","TXT (*.txt)")
        if p:
            with open(p,'w') as f: f.write(self._out.toPlainText())
            QMessageBox.information(self,"Saved",p)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 15 : OC & UNLOCK ───────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class OCTab(QWidget):
    def __init__(self):
        super().__init__()
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  ⚡  Overclocking & Power Limit Unlock"))
        # TDP
        tgb=QGroupBox("Intel Power Limits (TDP)"); tgl=QGridLayout(tgb)
        tgl.addWidget(QLabel("PL1 (W):"),0,0); self._pl1=QSpinBox(); self._pl1.setRange(5,300); self._pl1.setValue(45); tgl.addWidget(self._pl1,0,1)
        tgl.addWidget(QLabel("PL2 (W):"),0,2); self._pl2=QSpinBox(); self._pl2.setRange(5,300); self._pl2.setValue(90); tgl.addWidget(self._pl2,0,3)
        tgl.addWidget(QLabel("Tau (s):"),0,4); self._tau=QSpinBox(); self._tau.setRange(1,128); self._tau.setValue(28); tgl.addWidget(self._tau,0,5)
        btn_tdp=_btn("Generate MSR Command"); btn_tdp.clicked.connect(self._tdp)
        tgl.addWidget(btn_tdp,1,0,1,6); L.addWidget(tgb)
        # Turbo
        rgb=QGroupBox("Turbo Ratio Limits (per-core)"); rgl=QHBoxLayout(rgb)
        self._ratios=[]
        for i in range(8):
            rgl.addWidget(QLabel(f"{i+1}C:")); s=QSpinBox(); s.setRange(10,60); s.setValue(40); self._ratios.append(s); rgl.addWidget(s)
        btn_tr=_btn("Generate"); btn_tr.clicked.connect(self._turbo)
        rgl.addWidget(btn_tr); L.addWidget(rgb)
        # Brand
        bgb=QGroupBox("GRUB Unlock Script"); bgl=QVBoxLayout(bgb)
        br=QHBoxLayout()
        self._brand_cb=QComboBox()
        for b in BRAND_EFI_PROFILES: self._brand_cb.addItem(b)
        btn_gr=_btn("Generate GRUB"); btn_gr.clicked.connect(self._grub)
        br.addWidget(QLabel("Brand:")); br.addWidget(self._brand_cb); br.addWidget(btn_gr); br.addStretch()
        bgl.addLayout(br); L.addWidget(bgb)
        self._out=QPlainTextEdit(); self._out.setReadOnly(False); self._out.setFont(mono_font(10))
        L.addWidget(self._out,1)

    def _tdp(self):
        msr=build_power_limit_msr(self._pl1.value(),self._pl2.value(),self._tau.value())
        self._out.appendPlainText(f"# Power Limit MSR (0x610)\nwrmsr 0x610 0x{msr:016X}\n"
                                   f"# PL1={self._pl1.value()}W  PL2={self._pl2.value()}W  Tau={self._tau.value()}s\n")

    def _turbo(self):
        ratios=[s.value() for s in self._ratios]
        packed=encode_turbo_ratios(ratios)
        self._out.appendPlainText(f"# Turbo Ratio MSR (0x1AD)\nwrmsr 0x1AD 0x{packed:016X}\n# Ratios: {ratios}\n")

    def _grub(self):
        self._out.appendPlainText(generate_grub_unlock_script(self._brand_cb.currentText()))

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 16 : UNDERVOLTING ──────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class UVTab(QWidget):
    def __init__(self):
        super().__init__()
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🌡  Undervolting (Intel / AMD)"))
        tabs=QTabWidget()
        # Intel
        iw=QWidget(); il=QVBoxLayout(iw)
        il.addWidget(QLabel("Intel Voltage Offsets (MSR 0x150) — negative = undervolt:"))
        self._iv={}
        domains=[(0,"Core"),(1,"Cache"),(2,"SA (Sys Agent)"),(3,"iGPU"),(4,"DRAM")]
        for idx,name in domains:
            row=QHBoxLayout()
            row.addWidget(QLabel(f"{name}:"))
            sp=QSpinBox(); sp.setRange(-999,100); sp.setValue(0); sp.setSuffix(" mV")
            self._iv[idx]=sp; row.addWidget(sp); row.addStretch(); il.addLayout(row)
        btn_ig=_btn("Generate Intel MSR Commands"); btn_ig.clicked.connect(self._intel_gen)
        il.addWidget(btn_ig)
        self._i_out=QPlainTextEdit(); self._i_out.setReadOnly(True); self._i_out.setFont(mono_font(10))
        il.addWidget(self._i_out,1); tabs.addTab(iw,"Intel")
        # AMD
        aw=QWidget(); al=QVBoxLayout(aw)
        al.addWidget(QLabel("AMD Curve Optimizer (all-core):"))
        r=QHBoxLayout(); r.addWidget(QLabel("All-core CO:"))
        self._amd_all=QSpinBox(); self._amd_all.setRange(-30,30); r.addWidget(self._amd_all); r.addStretch()
        al.addLayout(r)
        al.addWidget(QLabel("Per-core CO (Core 0-15):"))
        self._amd_cores=[]
        for i in range(16):
            rr=QHBoxLayout(); rr.addWidget(QLabel(f"C{i}:"))
            s=QSpinBox(); s.setRange(-30,30); self._amd_cores.append(s); rr.addWidget(s); rr.addStretch()
            al.addLayout(rr)
        btn_ag=_btn("Generate AMD Ryzen Master Commands"); btn_ag.clicked.connect(self._amd_gen)
        al.addWidget(btn_ag)
        self._a_out=QPlainTextEdit(); self._a_out.setReadOnly(True); self._a_out.setFont(mono_font(10))
        al.addWidget(self._a_out,1); tabs.addTab(aw,"AMD")
        L.addWidget(tabs,1)

    def _intel_gen(self):
        lines=["# Intel Undervolting via MSR 0x150 (requires WinRing0 or msr-tools)"]
        for dom,sp in self._iv.items():
            mv=sp.value()
            lines.append(build_intel_uv_command(dom,mv)+f"  # Domain {dom}, {mv}mV")
        self._i_out.setPlainText('\n'.join(lines))

    def _amd_gen(self):
        lines=["# AMD Curve Optimizer","# Set via Ryzen Master API or BIOS Setup"]
        lines.append(f"All-core CO: {self._amd_all.value()}")
        for i,s in enumerate(self._amd_cores): lines.append(f"Core {i}: {s.value()}")
        self._a_out.setPlainText('\n'.join(lines))

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 17 : BRAND PROFILES ────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class BrandTab(QWidget):
    def __init__(self):
        super().__init__()
        L=QVBoxLayout(self); L.setSpacing(8)
        L.addWidget(section_label("  🏷  Brand OC / UV Support Matrix"))
        tbl=QTableWidget(len(BRAND_EFI_PROFILES),4)
        tbl.setHorizontalHeaderLabels(["Brand","CFG Lock Offset","OC Lock Offset","Power Limit Offset"])
        tbl.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        for i,(brand,prof) in enumerate(BRAND_EFI_PROFILES.items()):
            tbl.setItem(i,0,QTableWidgetItem(brand))
            tbl.setItem(i,1,QTableWidgetItem(f"0x{prof.get('cfg_lock',0):02X}"))
            tbl.setItem(i,2,QTableWidgetItem(f"0x{prof.get('overclocking_lock',0):02X}"))
            tbl.setItem(i,3,QTableWidgetItem(f"0x{prof.get('power_limit',0):02X}"))
        L.addWidget(tbl,1)

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 18 : SETTINGS ──────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class SettingsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._cfg=QSettings("BIOSForge","v3")
        L=QVBoxLayout(self); L.setSpacing(10)
        L.addWidget(section_label("  ⚙  Settings & Driver Paths"))
        # WinRing0
        gb1=QGroupBox("WinRing0x64.dll — MSR / PCI access"); g1=QVBoxLayout(gb1)
        r1=QHBoxLayout()
        self._ring0=QLineEdit(self._cfg.value("ring0_path","WinRing0x64.dll"))
        btn_r0b=_btn("Browse"); btn_r0b.clicked.connect(lambda: self._browse(self._ring0,"DLL (*.dll)"))
        btn_r0t=_btn("Test"); btn_r0t.clicked.connect(self._test_ring0)
        r1.addWidget(self._ring0,1); r1.addWidget(btn_r0b); r1.addWidget(btn_r0t)
        g1.addLayout(r1); L.addWidget(gb1)
        # FPT
        gb2=QGroupBox("fptw64.exe — Intel Flash Programming Tool"); g2=QVBoxLayout(gb2)
        r2=QHBoxLayout()
        self._fpt=QLineEdit(self._cfg.value("fpt_path","fptw64.exe"))
        btn_fb=_btn("Browse"); btn_fb.clicked.connect(lambda: self._browse(self._fpt,"EXE (*.exe)"))
        btn_ft=_btn("Test"); btn_ft.clicked.connect(self._test_fpt)
        r2.addWidget(self._fpt,1); r2.addWidget(btn_fb); r2.addWidget(btn_ft)
        g2.addLayout(r2); L.addWidget(gb2)
        # Options
        gb3=QGroupBox("Behaviour"); g3=QVBoxLayout(gb3)
        self._warn_flash=QCheckBox("Show flash warning dialog"); self._warn_flash.setChecked(True)
        self._warn_admin=QCheckBox("Warn if not running as Administrator"); self._warn_admin.setChecked(True)
        g3.addWidget(self._warn_flash); g3.addWidget(self._warn_admin); L.addWidget(gb3)
        # Apply / Reset
        br=QHBoxLayout()
        btn_ap=_btn("✅ Apply & Save"); btn_ap.clicked.connect(self._apply)
        btn_rst=_btn("🔄 Reset Defaults"); btn_rst.clicked.connect(self._reset)
        br.addWidget(btn_ap); br.addWidget(btn_rst); br.addStretch(); L.addLayout(br)
        # System info
        gb4=QGroupBox("System Information"); g4=QGridLayout(gb4)
        is_admin=False
        try: is_admin=bool(ctypes.windll.shell32.IsUserAnAdmin())
        except: pass
        g4.addWidget(QLabel("OS:"),0,0); g4.addWidget(QLabel(platform.platform()),0,1)
        g4.addWidget(QLabel("Python:"),1,0); g4.addWidget(QLabel(sys.version.split()[0]),1,1)
        g4.addWidget(QLabel("Admin:"),2,0)
        adm_lbl=QLabel("✅ Yes" if is_admin else "❌ No (some features disabled)")
        adm_lbl.setStyleSheet(f"color:{C_GREEN if is_admin else C_RED};")
        g4.addWidget(adm_lbl,2,1); L.addWidget(gb4)
        L.addStretch()
        self._status=QLabel(""); L.addWidget(self._status)

    def _browse(self,widget,filt):
        p,_=QFileDialog.getOpenFileName(self,"Select File","",filt)
        if p: widget.setText(p)

    def _test_ring0(self):
        p=self._ring0.text()
        if not os.path.exists(p): self._status.setText(f"❌ File not found: {p}"); return
        try:
            ctypes.WinDLL(p); self._status.setText(f"✅ WinRing0x64 loaded: {p}")
        except Exception as e: self._status.setText(f"❌ Load failed: {e}")

    def _test_fpt(self):
        p=self._fpt.text()
        if not os.path.exists(p): self._status.setText(f"❌ File not found: {p}"); return
        try:
            r=subprocess.run([p,"-?"],capture_output=True,timeout=5)
            self._status.setText(f"✅ FPT OK: {p} (exit {r.returncode})")
        except Exception as e: self._status.setText(f"❌ FPT test failed: {e}")

    def _apply(self):
        self._cfg.setValue("ring0_path",self._ring0.text())
        self._cfg.setValue("fpt_path",self._fpt.text()); self._cfg.sync()
        self._status.setText("✅ Settings saved")

    def _reset(self):
        self._ring0.setText("WinRing0x64.dll"); self._fpt.setText("fptw64.exe")
        self._apply()

# ═══════════════════════════════════════════════════════════════════════════════
#  ─── TAB 19 : ABOUT ─────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════
class AboutTab(QWidget):
    def __init__(self):
        super().__init__()
        L=QVBoxLayout(self)
        txt=QPlainTextEdit(); txt.setReadOnly(True); txt.setFont(mono_font(10))
        txt.setPlainText("""
BIOSForge v3.1  —  Universal BIOS Toolkit
==========================================
Author : BIOSForge Project
License: MIT

TABS
────
 1  File Ops         Open / hex-view / dump / flash BIOS images
 2  NVRAM Viewer     Parse EFI VSS varstores, export CSV
 3  CFG Lock         Auto-detect + live MSR read + GRUB script
 4  Logo             Extract / preview / replace OEM logos
 5  Flash Descriptor Intel IFD region parser + host unlock
 6  Boot Guard/ACM   FIT table + ACM/KM/BPM + Capsule detect
 7  Disassembler     Scan PE/MZ modules + x86-64 opcode decode
 8  Script IDE       Sandboxed Python patch scripting
 9  Database         Online microcode / GUID / CPU ID fetch
10  String Editor    Scan, filter, inline-edit ASCII strings
11  Patch Studio     Hex find/replace, byte patch, diff viewer
12  Batch            Apply script to multiple BIN files
13  Workspace        Project save/load with patch history
14  Integrity        SHA/MD5/checksum + firmware score 0-100
15  OC & Unlock      Intel TDP, turbo ratios, GRUB unlock
16  Undervolting     Intel MSR 0x150 (5 domains), AMD CO
17  Brand Profiles   OEM BIOS offset reference table
18  Settings         WinRing0 + FPT paths, options
19  About            This screen

SAFETY RULES
────────────
  ⚠  Always dump a backup BEFORE flashing
  ⚠  Boot Guard (ACM+KM+BPM) = signed flash only — wrong image bricks
  ⚠  Run as Administrator for MSR / SPI access
  ⚠  Verify GRUB setup_var offsets with RU.efi on your exact BIOS version
  ⚠  Never flash a modified image without matching checksum

REQUIREMENTS
────────────
  pip install PyQt5
  WinRing0x64.dll  (MSR writes — Settings tab)
  fptw64.exe       (Intel FPT for SPI dump/flash — Settings tab)
""")
        L.addWidget(txt)

# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN WINDOW
# ═══════════════════════════════════════════════════════════════════════════════
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BIOSForge v3.1  —  Universal BIOS Toolkit")
        self.resize(1280,820)

        # ── Instantiate all tabs ──────────────────────────────────────────────
        self.fo  = FileOpsTab()
        self.nv  = NVRAMTab()
        self.cl  = CFGLockTab()
        self.lo  = LogoTab()
        self.ifd = IFDTab()
        self.bg  = BGTab()
        self.ds  = DisasmTab()
        self.sc  = ScriptTab()
        self.db  = DatabaseTab()
        self.se  = StringEditorTab()
        self.ps  = PatchStudioTab()
        self.ba  = BatchTab()
        self.ws  = WorkspaceTab()
        self.ig  = IntegrityTab()
        self.oc  = OCTab()
        self.uv  = UVTab()
        self.br  = BrandTab()
        self.st  = SettingsTab()
        self.ab  = AboutTab()

        # ── Tab widget ────────────────────────────────────────────────────────
        tabs=QTabWidget()
        tabs.setTabPosition(QTabWidget.North)
        tabs.addTab(self.fo,  "📁 File Ops")
        tabs.addTab(self.nv,  "🗄 NVRAM")
        tabs.addTab(self.cl,  "🔒 CFG Lock")
        tabs.addTab(self.lo,  "🖼 Logo")
        tabs.addTab(self.ifd, "🗺 Flash Desc")
        tabs.addTab(self.bg,  "🛡 Boot Guard")
        tabs.addTab(self.ds,  "🔬 Disasm")
        tabs.addTab(self.sc,  "⚙ Script IDE")
        tabs.addTab(self.db,  "🌐 Database")
        tabs.addTab(self.se,  "🔤 Strings")
        tabs.addTab(self.ps,  "🩹 Patch Studio")
        tabs.addTab(self.ba,  "📦 Batch")
        tabs.addTab(self.ws,  "📁 Workspace")
        tabs.addTab(self.ig,  "🔐 Integrity")
        tabs.addTab(self.oc,  "⚡ OC & Unlock")
        tabs.addTab(self.uv,  "🌡 Undervolt")
        tabs.addTab(self.br,  "🏷 Brands")
        tabs.addTab(self.st,  "⚙ Settings")
        tabs.addTab(self.ab,  "ℹ About")
        self.setCentralWidget(tabs)

        # ── Status bar ────────────────────────────────────────────────────────
        self._sb=QStatusBar(); self.setStatusBar(self._sb)
        self._sb.showMessage("BIOSForge v3.1 — Ready.  Run as Administrator for full hardware access.")

        # ── Wire bios_loaded signal to all consumer tabs ───────────────────
        self.fo.bios_loaded.connect(self.nv.load_bios)
        self.fo.bios_loaded.connect(self.cl.load_bios)
        self.fo.bios_loaded.connect(self.lo.load_bios)
        self.fo.bios_loaded.connect(self.ifd.load_bios)
        self.fo.bios_loaded.connect(self.bg.load_bios)
        self.fo.bios_loaded.connect(self.ds.load_bios)
        self.fo.bios_loaded.connect(self.sc.load_bios)
        self.fo.bios_loaded.connect(self.se.load_bios)
        self.fo.bios_loaded.connect(self.ps.load_bios)
        self.fo.bios_loaded.connect(self.ws.load_bios)
        self.fo.bios_loaded.connect(self.ig.load_bios)
        self.fo.bios_loaded.connect(
            lambda info: self._sb.showMessage(
                f"Loaded: {Path(info.file_path).name}  |  {info.firmware_family.value}  |  {info.oem_brand.value}  |  {info.file_size:,} bytes"))

        # ── Admin warning ─────────────────────────────────────────────────────
        try:
            if not ctypes.windll.shell32.IsUserAnAdmin():
                QTimer.singleShot(500,lambda: QMessageBox.warning(
                    self,"Not Administrator",
                    "BIOSForge is not running as Administrator.\n\n"
                    "MSR reads/writes and SPI dump/flash will not work.\n"
                    "Right-click the script → Run as Administrator."))
        except: pass

def main():
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLE)
    w=MainWindow(); w.show()
    sys.exit(app.exec_())

if __name__=="__main__":
    main()
