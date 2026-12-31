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
};
template<> inline uint32_t Words<uint16_t>::mac(uint16_t a,uint16_t b,uint16_t z,uint16_t c) {
    return mac16(a,b,z,c);
}
}
}
#endif
