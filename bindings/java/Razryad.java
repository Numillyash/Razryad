package org.razryad;

/** Decimal adapter. Load the JNI bridge linked to the requested provider. */
public final class Razryad {
    static {
        String library = System.getenv("RAZRYAD_LIBRARY");
        String bridge = System.getProperty("razryad.bridge");
        if (library == null || bridge == null)
            throw new UnsatisfiedLinkError("Set RAZRYAD_LIBRARY and -Drazryad.bridge");
        System.load(library);
        System.load(bridge);
    }
    private Razryad() {}
    static void ensureLoaded() {}
    public enum Op { ADD, SUB, MUL, DIVREM, GCD, LCM, CMP, NEG, SQUARE, SQRTREM,
                     POW, ROOTREM, AND, OR, XOR, NOT, SHL, SHR, FACTORIAL, FIB, BINOM }
    private static native String compute(int op, String a, String b);
    public static String[] apply(Op op, String a, String b) {
        return compute(op.ordinal() + 1, a, b).split(" ");
    }
}
