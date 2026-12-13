"""Generate synthetic detector frames and the values used by the TikZ plots."""
from pathlib import Path
import numpy as np
from PIL import Image
import subprocess
HERE=Path(__file__).resolve().parent
P=HERE/'paper'
WORK=HERE.parent/'runs/sky/work'
def field(sigma,seed,density=75):
    rng=np.random.default_rng(seed)
    x,y=np.meshgrid(np.arange(480),np.arange(360))
    sky=40+.010*x+.015*y
    def star(a,b,f):
        return f*np.exp(-((x-a)**2+(y-b)**2)/(2*sigma**2))/(2*np.pi*sigma**2)
    for a,b,mag in rng.uniform([0,0,0],[480,360,1],(density,3)):
        if np.hypot(a-240,b-180)>42:sky+=star(a,b,10**(2.9+2.7*mag))
    sky+=star(240,180,16000)+star(254,186,38000)
    counts=rng.poisson(sky)+rng.normal(0,3,sky.shape)
    return np.uint8(np.clip(np.arcsinh((counts-31)/18)/5.8,0,1)*255)
def build():
    for name,sigma in [('sharp',2.5),('blurred',5.2)]:
        Image.fromarray(field(sigma,828)).save(P/(name+'.png'))
    for name in ('aperture','response'):
        subprocess.run(['lualatex','-no-shell-escape','-halt-on-error','-interaction=batchmode','-output-directory='+str(WORK),name+'.tex'],cwd=P,check=True,stdout=subprocess.DEVNULL)
        (P/(name+'.pdf')).write_bytes((WORK/(name+'.pdf')).read_bytes())
if __name__=='__main__':build()
