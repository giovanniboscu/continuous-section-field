"""Reproduce the four CUF curves from Carrera, Zappino & Li, Fig. 9."""
import csv
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

MODELS = [('LE', 'LE', '#cc3743','o',15075,-3.326,218.0),
          ('LE13_TE4',r'LE$^{×13}$–TE4$^{×7}$','#2254bf','^',10395,-3.227,217.4),
          ('LE9_TE7',r'LE$^{×9}$–TE7$^{×11}$','#ad309a','s',10629,-3.206,219.0),
          ('LE5_TE8',r'LE$^{×5}$–TE8$^{×15}$','#058145','D',10575,-2.938,219.9)]
OUT = ROOT/'output'/'Fig9'


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    fig,axes = plt.subplots(2,1,figsize=(8.4,9.7))
    fig.subplots_adjust(left=.125,right=.966,top=.89,bottom=.115,hspace=.38)
    fig.text(.125,.954,'C-section beam   /   Nodal kinematics',size=19,weight='bold',color='#162b43')
    fig.text(.125,.922,'Carrera, Zappino & Li   •   Figure 9     |     Free edge at 100 mm, 5 mm below the top face',size=10,color='#495e70')
    for ax,ref,scale in zip(axes,('w','stress'),(1,100)):
        x,v = np.loadtxt(ROOT/'fig9'/f'abaqus_{ref}.csv',skiprows=1,delimiter=',').T
        if ref=="stress":
            gaps = np.where(np.diff(x)>.012)[0]+1
            x,v = np.insert(x,gaps,np.nan),np.insert(v,gaps,np.nan)
        ax.plot(x,v/scale,color='#1e2732',lw=1.45,label='ABAQUS (digitized)')
        ax.set_xlim(-.01,1.01)
        ax.xaxis.set_major_locator(MultipleLocator(.1))
        ax.yaxis.set_major_locator(MultipleLocator(.5))
        ax.grid(True,ls=':',lw=.7,c='#b6c2ce')
        ax.set_xlabel('Longitudinal coordinate, y [m]')
        ax.spines[['right','top']].set_visible(False)
    axes[0].set(ylim=(-3.75,.5),ylabel='w [mm]')
    axes[1].set(ylim=(-.5,2.75),ylabel=r'$\sigma_{yy}$ [100 MPa]')
    axes[0].set_title('a   Vertical displacement',loc='left',weight='bold')
    axes[1].set_title('b   Axial stress',loc='left',weight='bold')
    table = []
    profiles = []
    for tag,title,col,marker,dofs,wref,sref in MODELS:
        path = ROOT/'output'/('Fig9_'+tag)/'profile.csv'
        rows = np.loadtxt(path, delimiter=',', skiprows=1)
        if rows.shape != (67, 4) or not np.isfinite(rows).all():
            raise ValueError(f'Invalid native profile: {path}')
        x,w,left,right = rows.T
        np.testing.assert_allclose(x[33],.5)
        ok = round(w[33],3)==wref and round(left[33],1)==sref
        table.append([tag,dofs,w[33],wref,left[33],sref,ok])
        for i,row in enumerate(rows):
            profiles.append([tag,i,*row])
        for ax,values in zip(axes,(w,left/100)):
            ax.plot(x,values,color=col,marker=marker,ms=3.7,mew=.85,
                    mfc='white' if marker in 'os' else col,lw=1.05,
                    ls='-' if tag=='LE' else '--',label=title)
    for name,header,data in [
        ('profiles','model,node,x_m,w_mm,sigma_left_MPa,sigma_right_MPa',profiles),
        ('midspan','model,ref_dof,w_mm,ref_w_mm,sigma_MPa,ref_sigma_MPa,match_at_printed_precision',table)]:
        with (OUT/(name+'.csv')).open('w',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(header.split(','))
            writer.writerows(data)
    for ax in axes:
        ax.legend(loc='upper right',bbox_to_anchor=(1,.73 if ax is axes[0] else 1),
                  frameon=True,edgecolor='none',framealpha=.95,fontsize=9)
    fig.text(.125,.042,'CUF: 67 nodes, 22 B4 elements. Shared nodes use the left stress limit. ABAQUS: graphical reference only.',size=8.5,color='#495e70')
    for fmt in ('png','pdf'):
        fig.savefig(OUT/f'Figure9.{fmt}',dpi=180)
    plt.close(fig)
    print('Output:',OUT)
    if not all(row[-1] for row in table):
        raise SystemExit('Check midspan.csv for deviations from Table 1.')


if __name__=='__main__':
    main()
