package org.razryad;

import java.lang.ref.PhantomReference;
import java.lang.ref.ReferenceQueue;
import java.util.Objects;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.razryad.Razryad.Op;

/** Immutable native integer. Close promptly in hot loops; GC is a fallback. */
public final class BigInt implements Comparable<BigInt>, AutoCloseable {
    private static native long parseNative(String text);
    private static native long decodeNative(byte[] data, int mode);
    private static native byte[] encodeNative(long ptr, int mode, int width);
    private static native void releaseNative(long ptr);
    private static native String formatNative(long ptr);
    private static native void applyNative(int op, long a, long b, long[] out);

    private static final ReferenceQueue<BigInt> QUEUE = new ReferenceQueue<>();
    private static final Set<Owner> LIVE = ConcurrentHashMap.newKeySet();

    static {
        Razryad.ensureLoaded();
        // Java 8 has no Cleaner. Only outstanding loans retain the referent.
        Thread reaper = new Thread(() -> {
            for (;;) {
                try { ((Owner) QUEUE.remove()).close(); }
                catch (InterruptedException ignored) { /* continue draining */ }
            }
        }, "Razryad native cleanup");
        reaper.setDaemon(true);
        reaper.start();
    }

    private static final class Owner extends PhantomReference<BigInt> {
        private long ptr;
        private int loans;
        private BigInt pinned;
        private boolean closed;

        Owner(BigInt target) { super(target, QUEUE); }
        synchronized void init(long address) {
            if (address == 0) throw new IllegalStateException("Missing native result");
            if (closed) throw new IllegalStateException("Owner closed");
            LIVE.add(this);
            ptr = address;
        }
        synchronized long borrow(BigInt target) {
            if (closed) throw new IllegalStateException("BigInt closed");
            pinned = target;
            loans++;
            return ptr;
        }
        synchronized void giveBack() {
            if (--loans == 0) {
                pinned = null;
                if (closed) free();
            }
        }
        synchronized void close() {
            if (closed) return;
            closed = true;
            if (loans == 0) free();
        }
        private void free() {
            LIVE.remove(this);
            clear();
            releaseNative(ptr);
            ptr = 0;
        }
    }

    private final Owner owner = new Owner(this);

    private static int mode(ByteOrder order, boolean signed) {
        return (signed ? 2 : 0) | (Objects.requireNonNull(order) == ByteOrder.LITTLE_ENDIAN ? 1 : 0);
    }
    public static BigInt fromRaw(byte[] data, ByteOrder order, boolean signed) {
        return decode(data, mode(order, signed));
    }
    public byte[] toRaw(ByteOrder order, boolean signed, int width) {
        if (width < 0) throw new IllegalArgumentException("Negative width");
        return encode(mode(order, signed), width);
    }
    public static BigInt fromHex(String text) {
        return decode(text.getBytes(StandardCharsets.US_ASCII), 4);
    }
    public String toHex() {
        return new String(encode(4, 0), StandardCharsets.US_ASCII);
    }
    public static BigInt fromBytes(byte[] data) { return decode(data, -1); }
    private static BigInt decode(byte[] data, int mode) {
        long[] slots = new long[1];
        slots[0] = decodeNative(Objects.requireNonNull(data, "data"), mode);
        try { return new BigInt(slots, 0); }
        finally { if (slots[0] != 0) releaseNative(slots[0]); }
    }
    public byte[] toBytes() { return encode(-1, 0); }
    private byte[] encode(int mode, int width) {
        long ptr = owner.borrow(this);
        try { return encodeNative(ptr, mode, width); } finally { owner.giveBack(); }
    }

    public BigInt(long x) { this(Long.toString(x)); }
    public BigInt(String text) {
        long ptr = parseNative(Objects.requireNonNull(text, "text"));
        try { owner.init(ptr); }
        catch (Throwable ex) { releaseNative(ptr); throw ex; }
    }
    private BigInt(long[] slots, int i) {
        owner.init(slots[i]);
        slots[i] = 0;
    }
    @Override public void close() { owner.close(); }

    public static final class Pair implements AutoCloseable {
        public final BigInt first;
        public final BigInt second;
        private Pair(long[] slots) {
            first = new BigInt(slots, 0);
            try { second = new BigInt(slots, 1); }
            catch (Throwable ex) { first.close(); throw ex; }
        }
        @Override public void close() { first.close(); second.close(); }
    }

    private void apply(Op op, BigInt other, long[] slots) {
        long a = owner.borrow(this);
        try {
            long b = other == null ? 0 : other.owner.borrow(other);
            try { applyNative(op.ordinal()+1, a, b, slots); }
            finally { if (other != null) other.owner.giveBack(); }
        } finally { owner.giveBack(); }
    }
    private BigInt one(Op op, BigInt other) {
        long[] slots = new long[1];
        try {
            apply(op, other, slots);
            return new BigInt(slots, 0);
        } finally { if (slots[0] != 0) releaseNative(slots[0]); }
    }
    private Pair pair(Op op, BigInt other) {
        long[] slots = new long[2];
        try {
            apply(op, other, slots);
            return new Pair(slots);
        } finally {
            for (long ptr : slots) if (ptr != 0) releaseNative(ptr);
        }
    }
    private BigInt indexed(Op op, int k) {
        try (BigInt index = new BigInt(k)) { return one(op, index); }
    }

    @Override public String toString() {
        long ptr = owner.borrow(this);
        try { return formatNative(ptr); } finally { owner.giveBack(); }
    }
    @Override public int hashCode() { return toString().hashCode(); }
    @Override public boolean equals(Object other) {
        return this == other || (other instanceof BigInt && compareTo((BigInt) other) == 0);
    }
    @Override public int compareTo(BigInt other) {
        try (BigInt result = one(Op.CMP, Objects.requireNonNull(other))) {
            return Integer.parseInt(result.toString());
        }
    }

    public BigInt add(BigInt other) {
        return one(Op.ADD, Objects.requireNonNull(other));
    }
    public BigInt subtract(BigInt other) {
        return one(Op.SUB, Objects.requireNonNull(other));
    }
    public BigInt multiply(BigInt other) {
        return one(Op.MUL, Objects.requireNonNull(other));
    }
    public BigInt gcd(BigInt other) {
        return one(Op.GCD, Objects.requireNonNull(other));
    }
    public BigInt lcm(BigInt other) {
        return one(Op.LCM, Objects.requireNonNull(other));
    }
    public BigInt and(BigInt other) {
        return one(Op.AND, Objects.requireNonNull(other));
    }
    public BigInt or(BigInt other) {
        return one(Op.OR, Objects.requireNonNull(other));
    }
    public BigInt xor(BigInt other) {
        return one(Op.XOR, Objects.requireNonNull(other));
    }
    public BigInt negate() {
        return one(Op.NEG, null);
    }
    public BigInt not() {
        return one(Op.NOT, null);
    }
    public BigInt square() {
        return one(Op.SQUARE, null);
    }
    public BigInt factorial() {
        return one(Op.FACTORIAL, null);
    }
    public BigInt fibonacci() {
        return one(Op.FIB, null);
    }
    public BigInt shiftLeft(int k) {
        return indexed(Op.SHL, k);
    }
    public BigInt shiftRight(int k) {
        return indexed(Op.SHR, k);
    }
    public BigInt pow(int k) {
        return indexed(Op.POW, k);
    }
    public BigInt binomial(int k) {
        return indexed(Op.BINOM, k);
    }
    public Pair divRem(BigInt other) {
        return pair(Op.DIVREM, Objects.requireNonNull(other));
    }
    public Pair sqrtRem() {
        return pair(Op.SQRTREM, null);
    }
    public Pair rootRem(int k) {
        try (BigInt index = new BigInt(k)) { return pair(Op.ROOTREM, index); }
    }
}
