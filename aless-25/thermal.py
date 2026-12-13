"""Read macOS's own thermal classification without changing power management."""
import ctypes
from ctypes import c_void_p,c_char_p
ctypes.CDLL('/System/Library/Frameworks/Foundation.framework/Foundation')
lib=ctypes.CDLL('/usr/lib/libobjc.A.dylib')
lib.objc_getClass.argtypes=[c_char_p];lib.objc_getClass.restype=c_void_p
lib.sel_registerName.argtypes=[c_char_p];lib.sel_registerName.restype=c_void_p
lib.objc_msgSend.argtypes=[c_void_p,c_void_p];lib.objc_msgSend.restype=c_void_p
info=lib.objc_msgSend(lib.objc_getClass(b'NSProcessInfo'),lib.sel_registerName(b'processInfo'))
state_selector=lib.sel_registerName(b'thermalState')
def thermal_state():return int(lib.objc_msgSend(info,state_selector) or 0)

import re,subprocess,time
def lid_open():
    info=subprocess.check_output(['ioreg','-r','-n','IOPMrootDomain','-d','1'],text=True)
    m=re.search(r'"AppleClamshellState"\s*=\s*(Yes|No)',info)
    return bool(m and m[1]=='No')
def wait_ready():
    while True:
        if lid_open() and thermal_state()==0:
            time.sleep(12)
            if lid_open() and thermal_state()==0:return
        else:time.sleep(30)
