import org.razryad.BigInt;
import org.razryad.Razryad;

public class Chain {
    public static void main(String[] args) {
        int count = Integer.parseInt(args[1]);
        try (BigInt y = new BigInt(args[0])) {
            for (int j=0; j<12; ++j) {
                if (args[2].equals("decimal")) {
                    String x = args[0];
                    long start = System.nanoTime();
                    for (int i=0; i<count; ++i)
                        x = Razryad.apply(Razryad.Op.ADD, x, args[0])[0];
                    System.out.println((System.nanoTime()-start) + " " + x);
                } else {
                    BigInt x = new BigInt(args[0]);
                    long start = System.nanoTime();
                    for (int i=0; i<count; ++i) {
                        BigInt next = x.add(y);
                        x.close();
                        x = next;
                    }
                    System.out.println((System.nanoTime()-start) + " " + x);
                    x.close();
                }
            }
        }
    }
}
