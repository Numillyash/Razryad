import org.razryad.Razryad;
import org.razryad.Razryad.Op;
import java.util.Arrays;

class Test {
    public static void main(String[] args) {
        if (!Arrays.equals(Razryad.apply(Op.DIVREM, "-7", "-3"), new String[]{"3","2"})
                || !Razryad.apply(Op.FIB, "100", null)[0].equals("354224848179261915075"))
            throw new AssertionError();
        try {
            Razryad.apply(Op.DIVREM, "1", "0");
            throw new AssertionError();
        } catch (ArithmeticException expected) {
            System.out.println("Java OK");
        }
    }
}
