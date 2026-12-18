package lease;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Обмен TSV через stdin/stdout. Без аргументов: распределение.
 * Режим "bench N": медиана времени allocate и пик занятой кучи.
 */
public final class Main {
    private static final int WARMUP = 5;

    public static void main(String[] args) throws IOException {
        PrintStream out = new PrintStream(System.out, false, StandardCharsets.UTF_8);
        PrintStream err = new PrintStream(System.err, true, StandardCharsets.UTF_8);
        try {
            run(args, out);
            out.flush();
        } catch (IllegalArgumentException | IndexOutOfBoundsException e) {
            err.println(e.getMessage());
            System.exit(1);
        }
    }

    private static void run(String[] args, PrintStream out) throws IOException {
        List<LeaseRequest> requests = new ArrayList<>();
        Map<Long, Integer> stock = new HashMap<>();
        long limit = 0;
        int rate = 0;
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        for (String line = in.readLine(); line != null; line = in.readLine()) {
            String[] f = line.split("\t");
            switch (f[0]) {
                case "LIMIT" -> {
                    limit = Long.parseLong(f[1]);
                    rate = Integer.parseInt(f[2]);
                }
                case "STOCK" -> stock.put(Long.parseLong(f[1]), Integer.parseInt(f[2]));
                case "REQ" -> requests.add(new LeaseRequest(Long.parseLong(f[1]), Long.parseLong(f[2]), f[3],
                        Long.parseLong(f[4]), Integer.parseInt(f[5]), Integer.parseInt(f[6]), f[7],
                        Integer.parseInt(f[8]), Long.parseLong(f[9]), Integer.parseInt(f[10])));
                default -> throw new IllegalArgumentException("Неизвестная строка протокола: " + f[0]);
            }
        }

        FundingAllocator allocator = new FundingAllocator();
        if (args.length == 2 && args[0].equals("bench")) {
            bench(allocator, Integer.parseInt(args[1]), requests, stock, limit, rate, out);
            return;
        }
        for (Decision d : allocator.allocate(requests, stock, limit, rate)) {
            out.print(String.join("\t", "DEC", Long.toString(d.id()), d.status().name(),
                    Integer.toString(d.score()), d.grade().name(), Integer.toString(d.rateBp()),
                    Long.toString(d.financed()), Long.toString(d.buyout()), Long.toString(d.payment()),
                    Long.toString(d.totalInterest())) + "\n");
        }
    }

    private static void bench(FundingAllocator allocator, int repeats, List<LeaseRequest> requests,
                              Map<Long, Integer> stock, long limit, int rate, PrintStream out) {
        for (int i = 0; i < WARMUP; i++) {
            allocator.allocate(requests, stock, limit, rate);
        }
        long[] times = new long[repeats];
        for (int i = 0; i < repeats; i++) {
            long start = System.nanoTime();
            allocator.allocate(requests, stock, limit, rate);
            times[i] = System.nanoTime() - start;
        }
        Arrays.sort(times);

        System.gc();
        List<MemoryPoolMXBean> heap = ManagementFactory.getMemoryPoolMXBeans().stream()
                .filter(p -> p.getType() == MemoryType.HEAP).toList();
        heap.forEach(MemoryPoolMXBean::resetPeakUsage);
        List<Decision> result = allocator.allocate(requests, stock, limit, rate);
        long peak = heap.stream().mapToLong(p -> p.getPeakUsage().getUsed()).sum();
        out.print("BENCH\t" + times[repeats / 2] + "\t" + peak + "\t" + result.size() + "\n");
    }
}
