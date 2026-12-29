"""Independent sparse raw spectral-flux replay from the exact public PCM16LE."""
from array import array
from bisect import bisect_right
import cmath
from functools import lru_cache
import math
import sys


@lru_cache(maxsize=1)
def geometry(rate):
    if rate!=16000:
        raise ValueError("spectral replay fixed capture clock")
    n=256
    while n<rate*.025:
        n*=2
    hop=rate//200
    # Independent radix-2 DIT, with direct twiddle angles and bit-reversed
    # indices (the original plan accumulates twiddles by multiplication).
    bits=n.bit_length()-1
    order=tuple(int(f"{i:0{bits}b}"[::-1],2) for i in range(n))
    window=tuple(.5-.5*math.cos(2*math.pi*i/(n-1)) for i in range(n))
    stages=[];length=2
    while length<=n:
        stages.append(tuple(cmath.exp(-2j*math.pi*j/length) for j in range(length//2)))
        length*=2
    bands=tuple(bisect_right((100,250,600,1500,4000),k*rate/n) for k in range(1,n//2+1))
    counts=tuple(bands.count(i) for i in range(6))
    return n,hop,order,window,tuple(stages),bands,counts


def replay(pcm,event_frames,rate=16000,frames=384000):
    """Compute spectra for admitted raw event frames directly from PCM."""
    if frames!=384000 or len(pcm)!=2*frames:
        raise ValueError("spectral replay PCM extent")
    n,hop,order,window,stages,bands,counts=geometry(rate)
    last=(frames-n)//hop
    samples=array("h");samples.frombytes(pcm)
    if samples.itemsize!=2:
        raise ValueError("spectral replay PCM16 unavailable")
    if sys.byteorder!="little":
        samples.byteswap()
    # Cache only adjacent windows actually needed by the emitted events.
    # No persistent state across tracks or another engine invocation.
    @lru_cache(maxsize=2)
    def spectrum(index):
        start=index*hop
        a=[samples[start+i]*window[i]/32768. for i in order]
        for w in stages:
            half=len(w);length=2*half
            for i in range(0,n,length):
                for j,twiddle in enumerate(w):
                    u=a[i+j];v=a[i+j+half]*twiddle
                    a[i+j]=u+v;a[i+j+half]=u-v
        return [math.log1p(100*abs(a[k])/n) for k in range(1,n//2+1)]
    previous=-1;result={}
    for t in event_frames:
        i,rem=divmod(t-n//2,hop)
        # Raw onset detector cannot emit the first or last feature, even
        # if the PCM window itself exists. Reject off-grid/fabricated clocks.
        if type(t) is not int or t<=previous or rem or not 1<=i<last:
            raise ValueError("spectral replay raw event clock")
        before=spectrum(i-1);after=spectrum(i)
        flux=[0.]*6
        for b,x,y in zip(bands,before,after):
            flux[b]+=max(0.,y-x)
        flux=[v/c if c else 0. for v,c in zip(flux,counts)]
        result[t]=flux
        previous=t
    return result


def verify(pcm,spectra,rate=16000,frames=384000):
    """Replay emitted raw events only, not the complete onset-selection clock."""
    observed=replay(pcm,spectra,rate,frames)
    for t,reported in spectra.items():
        if len(reported)!=6 or any(not math.isfinite(y) or y<0 or not math.isclose(x,y,rel_tol=1e-8,abs_tol=2e-12)
               for x,y in zip(observed[t],reported)):
            raise ValueError("spectral replay PCM flux mismatch")
    return len(spectra)
