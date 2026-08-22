package nl.tudelft.instrumentation.fuzzing;

import java.util.*;

/**
 * Branch Distance + Hill Climber fuzzer (Isolated Prefix-Preserving Mutation).
 */
public class FuzzingLab {

    static Random r = new Random();
    static List<String> currentTrace;
    static int traceLength = 10;
    static boolean isFinished = false;

    static final int NUM_MUTATIONS = 20;
    static final int RESTART_INTERVAL = 50;
    static final int MAX_TRACE_LENGTH = 30;
    static final int MIN_TRACE_LENGTH = 1;
    static final int ELITE_PREFIX_LENGTH = 3; // Added for Prefix Mutation

    static Map<String, Double> branchDistances = new LinkedHashMap<>();

    static Map<String, List<String>> bestTraces = new LinkedHashMap<>();

    static Set<String> uniqueErrors = new LinkedHashSet<>();

    static Set<String> visitedBranches = new LinkedHashSet<>();

    static List<String> traceBeingRun;

    static double currentTraceDistance = 0.0;

    static Set<String> branchesVisitedInCurrentTrace = new LinkedHashSet<>();
    static int maxBranchesInATrace = 0;
    static List<String> bestTraceForMaxBranches = new ArrayList<>();

    static List<String> hillClimberTrace = null;
    static double hillClimberDistance = Double.MAX_VALUE;
    static int stepsWithoutImprovement = 0;

    static long experimentStartTime = 0;

    static int levenshtein(String a, String b) {
        int la = a.length(), lb = b.length();
        int[][] dp = new int[la + 1][lb + 1];
        for (int i = 0; i <= la; i++) dp[i][0] = i;
        for (int j = 0; j <= lb; j++) dp[0][j] = j;
        for (int i = 1; i <= la; i++) {
            for (int j = 1; j <= lb; j++) {
                if (a.charAt(i - 1) == b.charAt(j - 1)) dp[i][j] = dp[i-1][j-1];
                else dp[i][j] = 1 + Math.min(dp[i-1][j-1], Math.min(dp[i-1][j], dp[i][j-1]));
            }
        }
        return dp[la][lb];
    }

    static double normalize(double d) {
        return d / (d + 1.0);
    }

    static final double K = 1.0;

    static double branchDistanceToTrue(MyVar condition) {
        if (condition == null) return 0.0;
        switch (condition.type) {

            case BOOL:
                return condition.value ? 0.0 : 1.0;

            case INT:
                return condition.int_value != 0 ? 0.0 : 1.0;

            case UNARY:
                if ("!".equals(condition.operator)) {
                    return branchDistanceToFalse(condition.left);
                }
                return 0.0;

            case BINARY: {
                String op = condition.operator;
                MyVar left  = condition.left;
                MyVar right = condition.right;

                if ("&&".equals(op)) {
                    return branchDistanceToTrue(left) + branchDistanceToTrue(right);
                }
                if ("||".equals(op)) {
                    return Math.min(branchDistanceToTrue(left), branchDistanceToTrue(right));
                }
                if ("^".equals(op)) {
                    return Math.min(branchDistanceToTrue(left) + branchDistanceToFalse(right),
                                    branchDistanceToFalse(left) + branchDistanceToTrue(right));
                }

                if ("==".equals(op) && left.type == TypeEnum.STRING
                                    && right.type == TypeEnum.STRING) {
                    return levenshtein(left.str_value, right.str_value);
                }
                if ("!=".equals(op) && left.type == TypeEnum.STRING
                                    && right.type == TypeEnum.STRING) {
                    return (!Objects.equals(left.str_value, right.str_value)) ? 0.0 : K;
                }

                double a_val = 0, b_val = 0;
                if (left.type  == TypeEnum.INT) a_val = left.int_value;
                if (right.type == TypeEnum.INT) b_val = right.int_value;

                switch (op) {
                    case "==":  return Math.abs(a_val - b_val);
                    case "!=":  return (a_val != b_val) ? 0.0 : K;
                    case "<":   return (a_val <  b_val) ? 0.0 : (a_val - b_val + K);
                    case "<=":  return (a_val <= b_val) ? 0.0 : (a_val - b_val);
                    case ">":   return (a_val >  b_val) ? 0.0 : (b_val - a_val + K);
                    case ">=":  return (a_val >= b_val) ? 0.0 : (b_val - a_val);
                    default:    return 0.0;
                }
            }

            default:
                return 0.0;
        }
    }

    static double branchDistanceToFalse(MyVar condition) {
        if (condition == null) return 0.0;
        switch (condition.type) {

            case BOOL:
                return condition.value ? 1.0 : 0.0;

            case INT:
                return condition.int_value == 0 ? 0.0 : Math.abs((double) condition.int_value);

            case UNARY:
                if ("!".equals(condition.operator)) {
                    return branchDistanceToTrue(condition.left);
                }
                return 0.0;

            case BINARY: {
                String op = condition.operator;
                MyVar left  = condition.left;
                MyVar right = condition.right;

                if ("&&".equals(op)) {
                    return Math.min(branchDistanceToFalse(left), branchDistanceToFalse(right));
                }
                if ("||".equals(op)) {
                    return branchDistanceToFalse(left) + branchDistanceToFalse(right);
                }
                if ("^".equals(op)) {
                    return Math.min(branchDistanceToTrue(left) + branchDistanceToTrue(right),
                                    branchDistanceToFalse(left) + branchDistanceToFalse(right));
                }

                if ("==".equals(op) && left.type == TypeEnum.STRING
                                    && right.type == TypeEnum.STRING) {
                    return (!Objects.equals(left.str_value, right.str_value)) ? 0.0 : K;
                }
                if ("!=".equals(op) && left.type == TypeEnum.STRING
                                    && right.type == TypeEnum.STRING) {
                    return levenshtein(left.str_value, right.str_value);
                }

                double a_val = 0, b_val = 0;
                if (left.type  == TypeEnum.INT) a_val = left.int_value;
                if (right.type == TypeEnum.INT) b_val = right.int_value;

                switch (op) {
                    case "==":  return (a_val != b_val) ? 0.0 : K;
                    case "!=":  return Math.abs(a_val - b_val);
                    case "<":   return (a_val >= b_val) ? 0.0 : (b_val - a_val);
                    case "<=":  return (a_val >  b_val) ? 0.0 : (b_val - a_val + K);
                    case ">":   return (a_val <= b_val) ? 0.0 : (a_val - b_val);
                    case ">=":  return (a_val <  b_val) ? 0.0 : (a_val - b_val + K);
                    default:    return 0.0;
                }
            }

            default:
                return 0.0;
        }
    }

    static void initialize(String[] inputSymbols) {
        currentTrace = generateRandomTrace(inputSymbols);
    }

    static void encounteredNewBranch(MyVar condition, boolean value, int line_nr) {
        String keyTaken    = line_nr + ":" + value;
        String keyOpposite = line_nr + ":" + (!value);

        double rawDistOpposite = value ? branchDistanceToFalse(condition) : branchDistanceToTrue(condition);
        double normDistOpposite = normalize(rawDistOpposite);

        updateBestDistance(keyTaken, 0.0);
        updateBestDistance(keyOpposite, normDistOpposite);

        visitedBranches.add(keyTaken);
        branchesVisitedInCurrentTrace.add(keyTaken);

        if (rawDistOpposite == 0.0) {
            visitedBranches.add(keyOpposite);
            branchesVisitedInCurrentTrace.add(keyOpposite);
        }

        if (!visitedBranches.contains(keyOpposite)) {
            currentTraceDistance += normDistOpposite;
        }
    }

    private static void updateBestDistance(String key, double dist) {
        double prev = branchDistances.getOrDefault(key, Double.MAX_VALUE);
        if (dist < prev) {
            branchDistances.put(key, dist);
            if (traceBeingRun != null) {
                bestTraces.put(key, new ArrayList<>(traceBeingRun));
            }
        }
    }

    // Replaced standard mutation with Prefix-Preserving Mutation
    static List<String> mutateWithPrefix(List<String> trace, String[] symbols) {
        if (trace == null || trace.isEmpty()) {
            return generateRandomTrace(symbols);
        }

        int prefixLen = Math.max(1, trace.size() - ELITE_PREFIX_LENGTH);
        List<String> mutated = new ArrayList<>(trace.subList(0, prefixLen));
        int tailLen = Math.max(1, trace.size() - prefixLen);

        for (int i = 0; i < tailLen; i++) {
            mutated.add(symbols[r.nextInt(symbols.length)]);
        }

        if (mutated.size() > MAX_TRACE_LENGTH) {
            mutated = new ArrayList<>(mutated.subList(0, MAX_TRACE_LENGTH));
        }

        if (mutated.size() < MAX_TRACE_LENGTH && r.nextBoolean()) {
            mutated.add(symbols[r.nextInt(symbols.length)]);
        }

        return mutated;
    }

    static List<String> generateRandomTrace(String[] symbols) {
        ArrayList<String> trace = new ArrayList<>();
        int len = MIN_TRACE_LENGTH + r.nextInt(traceLength);
        for (int i = 0; i < len; i++) {
            trace.add(symbols[r.nextInt(symbols.length)]);
        }
        return trace;
    }

    static double runTrace(List<String> trace) {
        traceBeingRun        = new ArrayList<>(trace);
        currentTraceDistance = 0.0;
        branchesVisitedInCurrentTrace.clear();
        DistanceTracker.runNextFuzzedSequence(trace.toArray(new String[0]));

        if (branchesVisitedInCurrentTrace.size() > maxBranchesInATrace) {
            maxBranchesInATrace     = branchesVisitedInCurrentTrace.size();
            bestTraceForMaxBranches = new ArrayList<>(traceBeingRun);
        }
        return currentTraceDistance;
    }

    static List<String> hillClimberNextTrace(String[] symbols) {
        if (hillClimberTrace == null) {
            hillClimberTrace    = generateRandomTrace(symbols);
            hillClimberDistance = Double.MAX_VALUE;
            stepsWithoutImprovement = 0;
        }

        if (stepsWithoutImprovement >= RESTART_INTERVAL) {
            if (!bestTraceForMaxBranches.isEmpty() && r.nextBoolean()) {
                hillClimberTrace = new ArrayList<>(bestTraceForMaxBranches);
            } else {
                hillClimberTrace = generateRandomTrace(symbols);
            }
            hillClimberDistance = Double.MAX_VALUE;
            stepsWithoutImprovement = 0;
        }

        List<String> bestMutation       = null;
        double       bestMutationDist   = Double.MAX_VALUE;

        for (int i = 0; i < NUM_MUTATIONS; i++) {
            // Apply only the Prefix-Preserving Mutation
            List<String> candidate = mutateWithPrefix(hillClimberTrace, symbols);

            double dist = runTrace(candidate);

            if (dist < bestMutationDist) {
                bestMutationDist = dist;
                bestMutation     = candidate;
            }
        }

        if (bestMutation != null && bestMutationDist < hillClimberDistance) {
            hillClimberTrace    = bestMutation;
            hillClimberDistance = bestMutationDist;
            stepsWithoutImprovement = 0;
        } else {
            stepsWithoutImprovement++;
        }

        return bestMutation != null ? bestMutation : hillClimberTrace;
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
            System.out.println("=== SUMMARY (Task 2 - Hill Climber) ===");
            System.out.println("Unique branches visited globally: " + visitedBranches.size());
            System.out.println("Max unique branches in a single trace: " + maxBranchesInATrace);
            System.out.println("Trace with max unique branches: " + bestTraceForMaxBranches);
            System.out.println("Unique errors found: " + uniqueErrors.size());
            uniqueErrors.forEach(e -> System.out.println("  " + e));
        }));

        initialize(DistanceTracker.inputSymbols);

        double initDist = runTrace(currentTrace);
        hillClimberTrace    = new ArrayList<>(currentTrace);
        hillClimberDistance = initDist;
        stepsWithoutImprovement = 0;

        long startTime = System.currentTimeMillis();
        long duration  = 5 * 60 * 1000;

        while (!isFinished && (System.currentTimeMillis() - startTime) < duration) {
            try {
                hillClimberNextTrace(DistanceTracker.inputSymbols);
            } catch (Exception e) {
                e.printStackTrace();
            }
        }

        System.exit(0);
    }
}