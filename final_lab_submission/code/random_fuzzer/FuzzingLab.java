package nl.tudelft.instrumentation.fuzzing;

import java.util.*;

/**
 * Random black-box fuzzer for Final Lab Task 1 (baseline comparison).
 */
public class FuzzingLab {

    static Random r = new Random();
    static int traceLength = 10;

    static final int MAX_TRACE_LENGTH = 30;
    static final int MIN_TRACE_LENGTH = 1;

    static Set<String> uniqueErrors = new LinkedHashSet<>();
    static Set<String> visitedBranches = new LinkedHashSet<>();
    static Set<String> branchesVisitedInCurrentTrace = new LinkedHashSet<>();

    static int maxBranchesInATrace = 0;
    static List<String> bestTraceForMaxBranches = new ArrayList<>();

    static long experimentStartTime = 0;

    static void initialize(String[] inputSymbols) {
    }

    static void encounteredNewBranch(MyVar condition, boolean value, int line_nr) {
        String keyTaken = line_nr + ":" + value;
        visitedBranches.add(keyTaken);
        branchesVisitedInCurrentTrace.add(keyTaken);
    }

    static List<String> generateRandomTrace(String[] symbols) {
        ArrayList<String> trace = new ArrayList<>();
        int len = MIN_TRACE_LENGTH + r.nextInt(traceLength);
        for (int i = 0; i < len; i++) {
            trace.add(symbols[r.nextInt(symbols.length)]);
        }
        return trace;
    }

    static void runTrace(List<String> trace) {
        branchesVisitedInCurrentTrace.clear();
        DistanceTracker.runNextFuzzedSequence(trace.toArray(new String[0]));

        if (branchesVisitedInCurrentTrace.size() > maxBranchesInATrace) {
            maxBranchesInATrace = branchesVisitedInCurrentTrace.size();
            bestTraceForMaxBranches = new ArrayList<>(trace);
        }
    }

    public static void output(String out) {
        if (out != null && out.toLowerCase().contains("error")) {
            if (uniqueErrors.add(out.trim())) {
                long elapsed = (System.currentTimeMillis() - experimentStartTime) / 1000;
                System.out.println("[NEW ERROR] " + out.trim()
                    + "  |  total unique errors: " + uniqueErrors.size()
                    + "  |  elapsed: " + elapsed + "s"
                    + "  |  total branches: " + visitedBranches.size());
            }
        } else {
            System.out.println(out);
        }
    }

    static void run() {
        experimentStartTime = System.currentTimeMillis();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            System.out.println("=== SUMMARY (Task 1 - Random Fuzzer) ===");
            System.out.println("Unique branches visited globally: " + visitedBranches.size());
            System.out.println("Max unique branches in a single trace: " + maxBranchesInATrace);
            System.out.println("Trace with max unique branches: " + bestTraceForMaxBranches);
            System.out.println("Unique errors found: " + uniqueErrors.size());
            uniqueErrors.forEach(e -> System.out.println("  " + e));
        }));

        initialize(DistanceTracker.inputSymbols);

        long startTime = System.currentTimeMillis();
        long duration = 5 * 60 * 1000;

        while ((System.currentTimeMillis() - startTime) < duration) {
            try {
                runTrace(generateRandomTrace(DistanceTracker.inputSymbols));
            } catch (Exception e) {
                e.printStackTrace();
            }
        }

        System.exit(0);
    }
}
