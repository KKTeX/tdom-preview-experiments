"""Deterministic mock journal article and a nested, page-indexed exposure catalogue."""
from pathlib import Path
import math,random,json,hashlib,subprocess,sys,shutil
import pymupdf as fitz
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
P=HERE/'paper'
RUN=ROOT/'runs/sky'
REF=RUN/'reference'
sys.path.insert(0,str(ROOT/'aless-25'))
from cases import splice
PRE=r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=22mm]{geometry}
\usepackage{graphicx}
\usepackage{xcolor}
\usepackage{booktabs}
\definecolor{sea}{HTML}{00586A}
\setlength{\parindent}{0pt}
\setlength{\parskip}{5pt}
\raggedbottom
\pdfextension info {/Author (Kosei Kawaguchi) /Title (Measuring faint companions in crowded stellar fields)}
\begin{document}
"""
IMG=r'\noindent\includegraphics[width=60mm]{blurred.png}\par'
HEAD=r"""{\color{sea}\sffamily\small SIMULATED OBSERVATIONS \hfill STELLAR PHOTOMETRY \quad / \quad RESEARCH NOTE}

{\color{sea}\hrule height 1pt}
\medskip

{\LARGE\bfseries Measuring faint companions in crowded stellar fields\par}
{\large Aperture losses and contamination in paired exposures\par}
{\small\itshape Synthetic observing programme F17 \hfill Methods and data release}

\textbf{Abstract.} A wider aperture collects more light from a faint star but also admits light from its neighbours. We simulate a pair of sources with a fixed separation and change the width of the point spread function. An eight-pixel aperture collects 99.4 percent of the isolated target flux in the sharper frame and 69.4 percent in the broader frame. We use a second extraction with a masked companion to distinguish aperture losses from contamination.

{\centering\includegraphics[width=137mm]{aperture.pdf}\par}
{\small\textbf{Figure 1.} Synthetic exposures of the same field. The cyan circle encloses the target. The dashed ring marks the background sample. The companion lies just outside the aperture.\par}

{\large\bfseries 1\quad Measuring the central pair}
"""
def target(n):
    endings={1:'We estimate the sky from the surrounding annulus and retain both flux measurements.',13:'The comparison exposure was taken at the same detector position as the target.',25:'For the final check we reverse the order of the two exposures.'}
    return '\n\n'.join(['The blue marker identifies the reference star. '+endings[n],
        r'\[ d = x + b. \]',r'The reading \(x\) is recorded before the offset is added.',
        'Downstream observations begin with an independent sky estimate.',
        'The offset is measured in units of the reference flux. A positive residual means that the companion contributed more light than the target lost outside the aperture.'])
def table(name,rows):
    return r'{\centering\begin{tabular}{@{}lrrrr@{}}\toprule '+name+r' \\ \midrule'+'\n'+'\n'.join(s+r' \\' for s in rows)+'\n'+r'\bottomrule\end{tabular}\par}'
def sheet(n):
    sigma=[2.5,3.2,4.1,5.2][(n-6)%4];sep=10+((n-6)//4)%21;ratio=[0.5,1,2.375,4,6,8][(n-6)//84%6]
    rng=random.Random(301+n)
    block=[r'{\color{sea}\sffamily\small F17 \quad / \quad SUPPLEMENTARY DATA \hfill FIELD SERIES %03d}'%(n-5),
        r'{\color{sea}\hrule height .8pt}',r'{\Large\bfseries Exposure set %03d \quad / \quad Aperture recovery\par}'%(n-5),
        r'In this field the two centroids are %d pixels apart. We use a Gaussian width of %.1f pixels and a companion-to-target flux ratio of %.3f. Each row gives a separate noise realization after subtraction of the companion model.'%(sep,sigma,ratio)]
    if n in (13,25):block.append(target(n))
    count=8 if n in (13,25) else 20
    rows=[];ratios=[]
    for i in range(count):
        f=16000*(1-math.exp(-32/sigma**2));sky=rng.uniform(39,48);err=math.sqrt(f+math.pi*64*(sky+9));value=rng.gauss(f,err);ratios.append(value/16000)
        rows.append(f'F{n-5:03d}-{i+1:02d} & {sky:.2f} & {value:.0f} & {err:.1f} & {value/16000:.4f}')
    block.extend([r'\textbf{Table S%d.} Independent aperture sums for field %03d. Flux and its uncertainty are in electrons. Recovery is expressed as a fraction of the injected flux.'%(n-5,n-5),
        table(r'Exposure & Sky (e$^-$/px) & Flux (e$^-$) & Error (e$^-$) & Recovery',rows),
        r'{\large\bfseries Residuals and quality control}',
        'The mean recovery for these %d exposures is %.4f. The isolated-source model predicts %.4f. The observed range extends from %.4f to %.4f. For the sky variance we include the read noise of three electrons per pixel.'%(count,sum(ratios)/count,f/16000,min(ratios),max(ratios)),
        r'\[ E(r) = 1-\exp\left(-\frac{r^2}{2\sigma^2}\right),\qquad r=8\ {\rm pixels}. \]',
        'The reference curve assumes exact centring. To reproduce this sheet, reset the random stream to seed %d and draw a sky level before drawing each aperture sum. The quoted error excludes uncertainty in the companion model.'%(301+n)])
    if n not in (13,25):
        block.extend(['The faintest measurement occurs in exposure %02d. Inspect the corresponding annulus before interpreting this point as intrinsic variability. A single low value in this series is consistent with detector noise.'%(ratios.index(min(ratios))+1),
        r'{\small\itshape Archive key F17/%03d. The underlying source intensities and all detector readings in this catalogue are simulated.\par}'%(n-5)])
    return '\n\n'.join(block)
NOTES=[
'The target centroid was fitted on the sharper frame and then held fixed. This separates a change in aperture loss from a change in the measured position.',
'The local sky estimate excludes the central pair. The same rejection threshold was applied to positive and negative excursions around the median.',
'The detector gain is one electron per count. Keeping the raw scale avoids an additional rounding error when the background is removed.',
'The aperture centre falls between columns in this exposure. Boundary pixels were weighted by the fraction of their area inside the circle.',
'The comparison star was masked before fitting the sky gradient. Without the mask its outer wings would bias the intercept upwards.',
'The orientation of the line joining the two stars was retained when the point spread function was broadened for the second extraction.',
'The input flux was assigned before the noise draw. Using the measured total as the denominator would correlate the recovery and its uncertainty.',
'The background map was evaluated at the centre of each pixel. Over the diameter of the aperture the fitted slope contributes less than one count.',
'The outer annulus was expanded by two pixels as a check on the local estimate. This change leaves the source aperture untouched.',
'The raw image contains a weak gradient along the longer detector axis. We subtracted the fitted plane from both exposures before forming a difference.',
'The companion amplitude was estimated outside the target aperture. The fit uses pixels at the same radius on the opposite side of the companion.',
'The reference star was checked for saturation before scaling either image. Saturated pixels would make the sharper exposure appear too faint.',
'The broad exposure was sampled at the same pixel spacing as the sharp exposure. No interpolation was applied to the measured sky counts.',
'The inner edge of the sky annulus lies beyond the companion centroid. Pixels closer to that centroid than to the target were omitted in a second pass.',
'The fit was repeated with a constant sky in place of the tilted plane. The difference was recorded as a separate background diagnostic.',
'The target flux was measured again after shifting the centre by half a pixel. This test isolates sensitivity to subpixel registration errors.',
'The variance estimate includes the source counts and the read variance of each aperture pixel. The sky model itself is treated as fixed.',
'The two exposures were processed independently before the flux ratio was formed. This preserves the distinction between shared and independent errors.',
'The outermost pixels of the frame were excluded from the comparison. A truncated sky ring there would change the effective background area.',
'The final aperture sum was stored alongside its uncertainty and seed. This permits another extraction with the same realization of the detector noise.']
PASTE='\n\n'.join(f'Supplementary note {i}. {t}' for i,t in enumerate(NOTES,1))
def body(n):
    pages=[HEAD+'\n'+target(1)+r"""

{\large\bfseries 2\quad Interpreting a change in seeing}

In an isolated image a broad profile always reduces the flux inside a fixed aperture. In a crowded field the wings of a brighter neighbour can reverse the sign of that effect. The two panels illustrate why inspecting the image is useful even when the flux ratio appears stable.

{\small\itshape Data statement. All stars and detector readings are simulated. This article is a fictional test manuscript.\par}"""]
    pages.extend([r"""{\color{sea}\sffamily F17 \hfill MODEL AND EXTRACTION}

{\Large\bfseries 3\quad What an aperture measures}

A pair of stars with constant luminosities can produce an apparent change in brightness when the width of the atmospheric blur changes. Consider an aperture centred on the fainter component. Light leaves the aperture as its profile broadens, while photons from the adjacent source enter through the same boundary. The signs of the two contributions are opposite.

For a circular Gaussian the radial integral has a closed form. If the total number of electrons from the target is \(F\), the fraction inside a circle of radius \(r\) is
\[ E(r)=\frac{1}{F}\int_0^r \frac{F}{\sigma^2}\,s\,\exp(-s^2/2\sigma^2)\,ds=1-\exp(-r^2/2\sigma^2). \]

{\centering\includegraphics[width=145mm]{response.pdf}\par}
{\small\textbf{Figure 2.} Predicted encircled energy of an isolated Gaussian source. The two dots show the fractions measured with our fixed radius. The curves differ most at small radii.\par}

{\large\bfseries 3.1\quad Synthetic detector frames}

We placed the target at column 240 and row 180 of a 480 by 360 pixel detector. Its companion lies fourteen columns to the right and six rows below it. We added field stars outside a central exclusion region, keeping their positions and intensities fixed across exposures. Each pixel received a Poisson draw from its expected count and an independent Gaussian read error.

The target supplies 16,000 electrons and the companion supplies 38,000. The sky contributes about 45 electrons per pixel near the target. These choices place the faint source well above the read noise while allowing the companion to affect the outer aperture.

{\large\bfseries 3.2\quad A matched comparison}

We compare the fixed aperture with the same extraction after subtracting a smooth companion model. Subtraction uses the known injected profile in this controlled experiment. A real observation would require an estimate from unsaturated stars in the field, introducing an additional source of uncertainty.

The model integral is continuous. Differences between the ideal curve and discrete pixel sums at small radii arise even when the detector has no noise. We therefore report the aperture radius together with every recovery estimate.""",
r"""{\color{sea}\sffamily F17 \hfill RESULTS}

{\Large\bfseries 4\quad Separating loss from contamination}

The nominal eight-pixel aperture nearly encloses the sharp target. The broader profile places almost a third of the light beyond the same boundary. An increase in radius recovers that light but brings the aperture closer to the centre of the companion.

\textbf{Table 1.} Predicted fractions in the isolated-source model. Each column gives a Gaussian width in pixels. These values precede noise injection.

"""+table(r'Radius (px) & 2.5 & 3.2 & 4.1 & 5.2',[str(rad)+' & '+' & '.join(f'{1-math.exp(-rad**2/(2*s**2)):.4f}' for s in (2.5,3.2,4.1,5.2)) for rad in [3,4,5,6,7,8,9,10,12,14,16]])+r"""

{\large\bfseries 4.1\quad Broad profiles near a close companion}

In the sharper frame the target and companion have distinct cores. The broad frame has a saddle that is difficult to locate by eye. The same aperture can therefore select the correct peak in one image and a blend in the other. We avoid recentering on the brightest pixel in the broad frame.

{\centering\includegraphics[width=60mm]{sharp.png}\hspace{5mm}\includegraphics[width=60mm]{blurred.png}\par}
{\small\textbf{Figure 3.} Unannotated detector cutouts with identical intensity limits. The apparent change in the central pair is produced by the profile width alone. Noise is drawn separately for each detector image.\par}

{\large\bfseries 4.2\quad A diagnostic for blended measurements}

If the measured flux rises as the image broadens, aperture loss alone cannot explain the observation. In that case we inspect the residual after subtracting the companion and compare the inferred flux with the continuous prediction. A residual that changes sign with separation is evidence for leakage across the aperture boundary.""",
r"""{\color{sea}\sffamily F17 \hfill UNCERTAINTY}

{\Large\bfseries 5\quad Uncertainty in a single exposure}

A background-subtracted count combines photon noise with fluctuations from the readout. Even a perfect model of the mean sky leaves a random term inside the aperture. The area therefore enters the error twice in practice, through the number of contributing pixels and through the uncertainty of an estimated background.

For the supplementary calculations the background level is known. Writing \(S\) for the mean sky per pixel, \(R\) for read noise and \(A\) for aperture area, we use
\[ V = F E(r)+A(S+R^2), \qquad A=\pi r^2. \]

The expression describes the scatter expected after perfect removal of the companion in a target-only simulation. It omits photon noise from the neighbour. This distinction matters most at small separation, where the companion contributes many photons even if its mean profile is known exactly.

{\large\bfseries 5.1\quad Sensitivity to extraction radius}

A larger radius increases the fraction of source light included in a measurement. Once the aperture extends past the bright core, the added source flux becomes small while the variance from the sky continues to grow. For a fixed background, maximizing the ratio of expected source counts to their standard deviation gives a practical starting radius.

\textbf{Table 2.} Illustrative errors in electrons for an isolated sharp target at a sky level of 45 electrons per pixel. Area is expressed in square pixels.

"""+table('Radius & Area & Signal & Error & Signal/error', [f'{r} & {math.pi*r*r:.1f} & {f:.0f} & {e:.1f} & {f/e:.1f}' for r in [3,4,5,6,7,8,10,12,14] for f in [16000*(1-math.exp(-r*r/12.5))] for e in [math.sqrt(f+math.pi*r*r*54)]])+r"""

{\large\bfseries 5.2\quad Repeated measurements}

We generated a new background and a new aperture sum for each row of the catalogue. Rows in one set share a width and a separation. They describe repeated measurements of a specified scene. Changing the random seed alters the noise realization without altering the analytical recovery fraction.

The simulated scatter is a lower bound for an observing programme that estimates its own companion profile. Correlated atmospheric errors would also limit the improvement obtained by averaging consecutive exposures.""",
r"""{\color{sea}\sffamily F17 \hfill DISCUSSION}

{\Large\bfseries 6\quad Choosing a comparison measurement}

The paired frames reveal two different ways in which a measurement can look reliable. In the first, a sufficiently wide aperture captures almost the entire target and receives negligible flux from other sources. In the second, a loss of target light happens to cancel light arriving from a neighbour. Only the first situation is robust to a small change in seeing.

{\large\bfseries 6.1\quad Where the model applies}

An isolated Gaussian has no extended scattering halo. A telescope with broad wings would put more target light beyond our chosen radius, making the difference between sharp and blurred images depend on the outer profile. The detector model also lacks charge transfer trails and saturation. Neither effect can be diagnosed from aperture sums alone.

Centroid error is especially important for close pairs. Replacing a fitted position with the location of the brightest pixel can move the aperture toward the companion. Measuring both profiles at positions obtained from a common reference frame isolates the effect of changing image width.

{\large\bfseries 6.2\quad Reconstructing the experiment}

The first figure shows the two detector images on an inverse hyperbolic sine scale. All quantitative calculations use linear counts. The central aperture has a radius of eight pixels, and the annulus extends from 24 to 34 pixels. The inner radius is large enough to keep the centre of the companion outside the sky sample.

For the isolated-source comparison, evaluate the radial integral at the desired width. Multiply by the injected target flux, add the sky and read variance in quadrature, then draw a Gaussian approximation to the aperture sum. The catalogue records both that draw and its expected uncertainty.

{\large\bfseries 7\quad Conclusions}

The reduction in enclosed flux between the two simulated widths is about thirty percentage points. A fixed aperture can therefore report a substantial change even when the intrinsic target is constant. Inspecting the neighbouring profile and repeating the measurement with a second aperture provides a way to recognize this failure.

{\large\bfseries Data availability}

The accompanying source package contains the two synthetic detector frames, the vector drawings and a deterministic generator. The optional supplementary catalogue reports repeated noise realizations for different input configurations. Every catalogue sheet is self-contained so that a particular exposure can be reconstructed from its printed seed.

{\small\itshape This fictional study was prepared as a typesetting benchmark. It contains no astronomical observations of real objects.\par}"""])
    return PRE+'\n\n\\newpage\n\n'.join(pages[:n]+[sheet(j) for j in range(6,n+1)])+'\n\\end{document}\n'
if __name__=='__main__':
    for n in [1,5,25,100,500]:
        (P/f'sky{n}.tex').write_text(body(n))
        subprocess.run(['lualatex','-no-shell-escape','-interaction=batchmode','-halt-on-error','-output-directory='+str(REF),f'sky{n}.tex'],cwd=P,stdout=subprocess.DEVNULL,check=True)
        with fitz.open(REF/f'sky{n}.pdf') as doc:
            print(n,len(doc),[(page.number+1,round(page.search_for('Downstream observations')[0].y0)) for page in list(doc)[:27] if page.search_for('Downstream observations')],flush=True)
