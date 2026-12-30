    /// W64 words; None means use rectangular schoolbook multiplication.
    pub fn karatsuba_size(a:usize,b:usize)->Option<usize> {
        let n=a.max(b);
        if !(48..=512).contains(&n) || n-a.min(b)>n/16 {return None}
        let mut unit=1;
        while n>24*unit {unit*=2;}
        let padded=n.div_ceil(unit)*unit;
        if n<64 && (a!=b || padded!=n) {return None}
        Some(padded)
    }

    pub fn mul(&self,other:&Self)->Self {
        let (a,b)=(self.words(),other.words());
        let Some(n)=Self::karatsuba_size(a.len(),b.len()) else {
            return self.mul_school(other);
        };
        let work=karatsuba::work(n,24);
        let mut tmp=vec![0;work+n*(usize::from(a.len()!=n)+usize::from(b.len()!=n))];
        let (scratch,pads)=tmp.split_at_mut(work);
        let (left,right)=pads.split_at_mut(if a.len()!=n {n} else {0});
        fn pad<'a>(x:&'a [u64],dst:&'a mut [u64])->&'a [u64] {
            if dst.is_empty() {return x}
            dst[..x.len()].copy_from_slice(x);
            dst
        }
        let mut out=vec![0;2*n];
        karatsuba::w64::multi(pad(a,left),pad(b,right),&mut out,scratch,24);
        Self::from_words(out)
    }
