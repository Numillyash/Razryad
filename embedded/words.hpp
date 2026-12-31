#ifndef RAZRYAD_WORDS_HPP
#define RAZRYAD_WORDS_HPP
#include "mac.hpp"
#include <stddef.h>

namespace razryad {
namespace buffers {
template<class W> struct Wide;
template<> struct Wide<uint8_t> { typedef uint16_t Type; };
template<> struct Wide<uint16_t> { typedef uint32_t Type; };
template<> struct Wide<uint32_t> { typedef uint64_t Type; };
enum class Logic { And, Or, Xor };

// Nonempty, unsigned, little-endian arrays. No writable aliases.
template<class W> class Words {
    typedef typename Wide<W>::Type D;
    static const unsigned bits = sizeof(W)*8;
public:
    struct Input { const W* p; size_t n; };
    struct Output { W* p; size_t n; };
private:
    static bool valid(Input x) {
        const uintptr_t p = reinterpret_cast<uintptr_t>(x.p);
        return p && p % alignof(W) == 0 && x.n && x.n <= (UINTPTR_MAX-p)/sizeof(W);
    }
    static bool disjoint(Input x, Input y) {
        const uintptr_t a = reinterpret_cast<uintptr_t>(x.p);
        const uintptr_t b = reinterpret_cast<uintptr_t>(y.p);
        return a+x.n*sizeof(W) <= b || b+y.n*sizeof(W) <= a;
    }
    static bool ready(Input a, Input b, Output z, size_t need) {
        const Input out = {z.p,z.n};
        return z.n >= need && valid(a) && valid(b) && valid(out)
            && disjoint(a,out) && disjoint(b,out);
    }
    static int cmp(const W* a, const W* b, size_t n) {
        while (n--) if (a[n]!=b[n]) return a[n]<b[n] ? -1 : 1;
        return 0;
    }
    static void minus_words(const W* a, const W* b, W* out, size_t n) {
        D borrow=0;
        for (size_t i=0;i<n;++i) {
            const D x=a[i], y=D(b[i])+borrow;
            out[i]=W(x-y);
            borrow=x<y;
        }
    }
    static D mac(W x,W y,W z,W c) { return D(x)*D(y)+z+c; }
public:
    static bool compare(Input a, Input b, int& result) {
        if (!valid(a) || !valid(b) || a.n!=b.n) return false;
        result=cmp(a.p,b.p,a.n);
        return true;
    }
    static bool add_into(Input a, Input b, Output z) {
        if (a.n!=b.n || a.n==SIZE_MAX || !ready(a,b,z,a.n+1)) return false;
        D carry=0;
        for (size_t i=0;i<a.n;++i) {
            const D t=D(a.p[i])+b.p[i]+carry;
            z.p[i]=W(t);
            carry=t>>bits;
        }
        z.p[a.n]=W(carry);
        return true;
    }
    static bool sub_into(Input a, Input b, Output z) {
        if (a.n!=b.n || !ready(a,b,z,a.n) || cmp(a.p,b.p,a.n)<0) return false;
        minus_words(a.p,b.p,z.p,a.n);
        return true;
    }
    static bool logic_into(Input a, Input b, Logic op, Output z) {
        if (a.n!=b.n || !ready(a,b,z,a.n)) return false;
        for (size_t i=0;i<a.n;++i) {
            W x=a.p[i], y=b.p[i];
            z.p[i]=op==Logic::And ? x&y : op==Logic::Or ? x|y : x^y;
        }
        return true;
    }
    static bool not_into(Input a, Output z) {
        if (!ready(a,a,z,a.n)) return false;
        for (size_t i=0;i<a.n;++i) z.p[i]=W(~a.p[i]);
        return true;
    }
    // Logical shift within n words; bits outside this width are discarded.
    static bool shift_into(Input a, size_t k, bool left, Output z) {
        if (!ready(a,a,z,a.n)) return false;
        const size_t d=k/bits;
        const unsigned s=k%bits;
        for (size_t i=0;i<a.n;++i) {
            W v=0;
            if (left && i>=d) {
                size_t j=i-d;
                v=W(D(a.p[j])<<s);
                if (s && j) v|=a.p[j-1]>>(bits-s);
            } else if (!left && d<a.n-i) {
                size_t j=i+d;
                v=a.p[j]>>s;
                if (s && j+1<a.n) v|=W(D(a.p[j+1])<<(bits-s));
            }
            z.p[i]=v;
        }
        return true;
    }
    static bool mul_into(Input a, Input b, Output z) {
        if (a.n>SIZE_MAX-b.n || !ready(a,b,z,a.n+b.n)) return false;
        for (size_t i=0;i<a.n+b.n;++i) z.p[i]=0;
        for (size_t i=0;i<a.n;++i) {
            W carry=0;
            for (size_t j=0;j<b.n;++j) {
                const D t=mac(a.p[i],b.p[j],z.p[i+j],carry);
                z.p[i+j]=W(t);
                carry=W(t>>bits);
            }
            z.p[i+b.n]=carry;
        }
        return true;
    }
    static bool divrem_into(Input a, Input b, Output q, Output r) {
        if (!ready(a,b,q,a.n) || !ready(a,b,r,b.n) || !disjoint({q.p,q.n},{r.p,r.n})) return false;
        size_t used=b.n;
        while (used && !b.p[used-1]) --used;
        if (!used) return false;
        for (size_t j=0;j<b.n;++j) r.p[j]=0;
        for (size_t i=a.n;i--;) {
            q.p[i]=0;
            for (unsigned k=bits;k--;) {
                W carry=(a.p[i]>>k)&1;
                for (size_t j=0;j<used;++j) {
                    const D t=(D(r.p[j])<<1)|carry;
                    r.p[j]=W(t);
                    carry=W(t>>bits);
                }
                // Before shifting r < b, so one subtraction suffices.
                if (carry || cmp(r.p,b.p,used)>=0) {
                    minus_words(r.p,b.p,r.p,used);
                    q.p[i]|=W(D(1)<<k);
                }
            }
        }
        return true;
    }
    // Each operation below uses four caller-owned n-word slots.
    static size_t math_words(size_t n) {
        return n && n<=SIZE_MAX/(4*sizeof(W)) ? 4*n : 0;
    }
private:
    static bool math_ready(Input a, Input b, Output z, Output work) {
        const size_t need=math_words(a.n);
        return need && a.n==b.n && ready(a,b,z,a.n) && ready(a,b,work,need)
            && disjoint({z.p,z.n},{work.p,work.n});
    }
    static bool empty_words(const W* p, size_t n) {
        while (n) if (p[--n]) return false;
        return true;
    }
    static void copy_words(W* dst,const W* src,size_t n) {
        for (size_t i=0;i<n;++i) dst[i]=src[i];
    }
    static void unit(W* dst,size_t n) {
        for (size_t i=0;i<n;++i) dst[i]=W(i==0);
    }
    // Compute in a full-width temporary; commit only if the upper half is zero.
    static bool times(W* x,const W* y,W* tmp,size_t n) {
        if (!mul_into({x,n},{y,n},{tmp,2*n}) || !empty_words(tmp+n,n)) return false;
        copy_words(x,tmp,n);
        return true;
    }
    static bool power(Input a,uint16_t e,W* x,W* tmp) {
        unit(x,a.n);
        if (!e) return true;
        uint16_t bit=0x8000;
        while (!(bit&e)) bit>>=1;
        copy_words(x,a.p,a.n);
        while ((bit>>=1)!=0) {
            if (!times(x,x,tmp,a.n)) return false;
            if ((bit&e) && !times(x,a.p,tmp,a.n)) return false;
        }
        return true;
    }
    static bool euclid(Input a,Input b,W* x) {
        const size_t n=a.n;
        W* y=x+n;
        copy_words(x,a.p,n);
        copy_words(y,b.p,n);
        while (!empty_words(y,n)) {
            if (!divrem_into({x,n},{y,n},{x+2*n,n},{x+3*n,n})) return false;
            copy_words(x,y,n);
            copy_words(y,x+3*n,n);
        }
        return true;
    }
public:
    static bool gcd_into(Input a,Input b,Output z,Output work) {
        if (!math_ready(a,b,z,work) || !euclid(a,b,work.p)) return false;
        copy_words(z.p,work.p,a.n);
        return true;
    }
    static bool lcm_into(Input a,Input b,Output z,Output work) {
        if (!math_ready(a,b,z,work)) return false;
        const size_t n=a.n;
        if (empty_words(a.p,n) || empty_words(b.p,n)) {
            for (size_t i=0;i<n;++i) z.p[i]=0;
            return true;
        }
        W* x=work.p;
        if (!euclid(a,b,x) || !divrem_into(a,{x,n},{x+n,n},{x+2*n,n}) ||
            !times(x+n,b.p,x+2*n,n)) return false;
        copy_words(z.p,x+n,n);
        return true;
    }
    static bool pow_into(Input a,uint16_t e,Output z,Output work) {
        if (!math_ready(a,a,z,work) || !power(a,e,work.p,work.p+a.n)) return false;
        copy_words(z.p,work.p,a.n);
        return true;
    }
    static bool factorial_into(uint16_t k,Output z,Output work) {
        const size_t n=z.n;
        if (!math_words(n) || !valid({z.p,n}) || !valid({work.p,work.n}) ||
            work.n<4*n || !disjoint({z.p,n},{work.p,work.n})) return false;
        W* x=work.p;
        unit(x,n);
        for (uint32_t i=2;i<=k;++i) {
            uint32_t v=i;
            for (size_t j=0;j<n;++j) {
                x[n+j]=W(v);
                v=(v>>1)>>(bits-1);
            }
            if (v || !times(x,x+n,x+2*n,n)) return false;
        }
        copy_words(z.p,x,n);
        return true;
    }
    static bool rootrem_into(Input a,uint16_t degree,Output z,Output rem,Output work) {
        const size_t n=a.n;
        if (!degree || n>SIZE_MAX/bits || !math_ready(a,a,z,work) ||
            !math_ready(a,a,rem,work) || !disjoint({z.p,z.n},{rem.p,rem.n})) return false;
        W* x=work.p;
        for (size_t i=0;i<n;++i) x[i]=0;
        for (size_t i=(n*bits-1)/degree+1;i--;) {
            const W mask=W(D(1)<<(i%bits));
            x[i/bits]|=mask;
            if (!power({x,n},degree,x+n,x+2*n) || cmp(x+n,a.p,n)>0)
                x[i/bits]^=mask;
        }
        if (!power({x,n},degree,x+n,x+2*n)) return false;
        minus_words(a.p,x+n,rem.p,n);
        copy_words(z.p,x,n);
        return true;
    }
};
template<> inline uint32_t Words<uint16_t>::mac(uint16_t a,uint16_t b,uint16_t z,uint16_t c) {
    return mac16(a,b,z,c);
}
}
}
#endif
