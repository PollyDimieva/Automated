package nl.tudelft.instrumentation.fuzzing;

import java.util.*;

public class FuzzingLab {

    static Random r = new Random();
    static List<String> currentTrace;
    static int traceLength = 10;
    static boolean isFinished = false;

    static final int NUM_MUTATIONS    = 20;
    static final int MAX_TRACE_LENGTH = 30;
    static final int MIN_TRACE_LENGTH = 1;
    static final int STAGNATION_THRESHOLD = 100;

    static Map<String, Double>       branchDistances = new LinkedHashMap<>();
    static Map<String, List<String>> bestTraces      = new LinkedHashMap<>();
    static Set<String>               uniqueErrors    = new LinkedHashSet<>();
    static Set<String>               visitedBranches = new LinkedHashSet<>();
    static List<String>              traceBeingRun;
    static double                    currentTraceDistance = 0.0;

    static Set<String>  branchesVisitedInCurrentTrace = new LinkedHashSet<>();
    static int          maxBranchesInATrace           = 0;
    static List<String> bestTraceForMaxBranches       = new ArrayList<>();

    static List<String> hillClimberTrace    = null;
    static double       hillClimberDistance = Double.MAX_VALUE;

    static int  stepsWithoutImprovement = 0;
    static int  totalRestarts           = 0;
    static int  errorsAfterLastRestart  = 0;
    static List<List<String>> eliteTraces = new ArrayList<>();

    static long experimentStartTime = 0;

    static int levenshtein(String a, String b) {
        int la = a.length(), lb = b.length();
        int[][] dp = new int[la + 1][lb + 1];
        for (int i = 0; i <= la; i++) dp[i][0] = i;
        for (int j = 0; j <= lb; j++) dp[0][j] = j;
        for (int i = 1; i <= la; i++)
            for (int j = 1; j <= lb; j++)
                if (a.charAt(i - 1) == b.charAt(j - 1)) dp[i][j] = dp[i-1][j-1];
                else dp[i][j] = 1 + Math.min(dp[i-1][j-1], Math.min(dp[i-1][j], dp[i][j-1]));
        return dp[la][lb];
    }

    static double normalize(double d) {
        return d / (d + 1.0);
    }

    static final double K = 1.0;


    static double branchDistanceToTrue(MyVar condition) {
        if (condition == null) return 0.0;
        switch (condition.type) {
            case BOOL: return condition.value ? 0.0 : 1.0;
            case INT:  return condition.int_value != 0 ? 0.0 : 1.0;
            case UNARY:
                if ("!".equals(condition.operator)) return branchDistanceToFalse(condition.left);
                return 0.0;
            case BINARY: {
                String op = condition.operator;
                MyVar left = condition.left, right = condition.right;
                if ("&&".equals(op)) return branchDistanceToTrue(left) + branchDistanceToTrue(right);
                if ("||".equals(op)) return Math.min(branchDistanceToTrue(left), branchDistanceToTrue(right));
                if ("^".equals(op))  return Math.min(
                    branchDistanceToTrue(left)  + branchDistanceToFalse(right),
                    branchDistanceToFalse(left) + branchDistanceToTrue(right));
                if ("==".equals(op) && left.type == TypeEnum.STRING && right.type == TypeEnum.STRING)
                    return levenshtein(left.str_value, right.str_value);
                if ("!=".equals(op) && left.type == TypeEnum.STRING && right.type == TypeEnum.STRING)
                    return (!Objects.equals(left.str_value, right.str_value)) ? 0.0 : K;
                double a = 0, b = 0;
                if (left.type  == TypeEnum.INT) a = left.int_value;
                if (right.type == TypeEnum.INT) b = right.int_value;
                switch (op) {
                    case "==": return Math.abs(a - b);
                    case "!=": return (a != b) ? 0.0 : K;
                    case "<":  return (a <  b) ? 0.0 : (a - b + K);
                    case "<=": return (a <= b) ? 0.0 : (a - b);
                    case ">":  return (a >  b) ? 0.0 : (b - a + K);
                    case ">=": return (a >= b) ? 0.0 : (b - a);
                    default:   return 0.0;
                }
            }
            default: return 0.0;
        }
    }

    static double branchDistanceToFalse(MyVar condition) {
        if (condition == null) return 0.0;
        switch (condition.type) {
            case BOOL: return condition.value ? 1.0 : 0.0;
            case INT:  return condition.int_value == 0 ? 0.0 : Math.abs((double) condition.int_value);
            case UNARY:
                if ("!".equals(condition.operator)) return branchDistanceToTrue(condition.left);
                return 0.0;
            case BINARY: {
                String op = condition.operator;
                MyVar left = condition.left, right = condition.right;
                if ("&&".equals(op)) return Math.min(branchDistanceToFalse(left), branchDistanceToFalse(right));
                if ("||".equals(op)) return branchDistanceToFalse(left) + branchDistanceToFalse(right);
                if ("^".equals(op))  return Math.min(
                    branchDistanceToTrue(left)  + branchDistanceToTrue(right),
                    branchDistanceToFalse(left) + branchDistanceToFalse(right));
                if ("==".equals(op) && left.type == TypeEnum.STRING && right.type == TypeEnum.STRING)
                    return (!Objects.equals(left.str_value, right.str_value)) ? 0.0 : K;
                if ("!=".equals(op) && left.type == TypeEnum.STRING && right.type == TypeEnum.STRING)
                    return levenshtein(left.str_value, right.str_value);
                double a = 0, b = 0;
                if (left.type  == TypeEnum.INT) a = left.int_value;
                if (right.type == TypeEnum.INT) b = right.int_value;
                switch (op) {
                    case "==": return (a != b) ? 0.0 : K;
                    case "!=": return Math.abs(a - b);
                    case "<":  return (a >= b) ? 0.0 : (b - a);
                    case "<=": return (a >  b) ? 0.0 : (b - a + K);
                    case ">":  return (a <= b) ? 0.0 : (a - b);
                    case ">=": return (a <  b) ? 0.0 : (a - b + K);
                    default:   return 0.0;
                }
            }
            default: return 0.0;
        }
    }


    static void initialize(String[] inputSymbols) {
        currentTrace = generateRandomTrace(inputSymbols);
    }

    static void encounteredNewBranch(MyVar condition, boolean value, int line_nr) {
        String keyTaken    = line_nr + ":" + value;
        String keyOpposite = line_nr + ":" + (!value);

        double rawDistOpposite  = value ? branchDistanceToFalse(condition) : branchDistanceToTrue(condition);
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
            if (traceBeingRun != null) bestTraces.put(key, new ArrayList<>(traceBeingRun));
        }
    }


    static List<String> mutate(List<String> trace, String[] symbols) {
        List<String> mutated = new ArrayList<>(trace);
        int op = r.nextInt(3);
        switch (op) {
            case 0:
                if (!mutated.isEmpty())
                    mutated.set(r.nextInt(mutated.size()), symbols[r.nextInt(symbols.length)]);
                break;
            case 1:
                if (mutated.size() < MAX_TRACE_LENGTH)
                    mutated.add(r.nextInt(mutated.size() + 1), symbols[r.nextInt(symbols.length)]);
                break;
            case 2:
                if (mutated.size() > MIN_TRACE_LENGTH)
                    mutated.remove(r.nextInt(mutated.size()));
                break;
        }
        return mutated;
    }

    static List<String> generateRandomTrace(String[] symbols) {
        ArrayList<String> trace = new ArrayList<>();
        int len = MIN_TRACE_LENGTH + r.nextInt(traceLength);
        for (int i = 0; i < len; i++) trace.add(symbols[r.nextInt(symbols.length)]);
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


    static double evaluateCandidate(List<String> candidate) {
        double dist = runTrace(candidate);
        int coverage = branchesVisitedInCurrentTrace.size();
        int newBranches = 0;
        for (String branch : branchesVisitedInCurrentTrace) {
            if (!visitedBranches.contains(branch)) {
                newBranches++;
            }
        }
        return dist - 0.15 * newBranches - 0.05 * coverage;
    }

    static List<String> pickRestartSeed(String[] symbols) {
        if (!eliteTraces.isEmpty()) {
            return new ArrayList<>(eliteTraces.get(r.nextInt(eliteTraces.size())));
        }
        return generateRandomTrace(symbols);
    }

    static void recordEliteTrace(List<String> trace) {
        if (trace == null || trace.isEmpty()) {
            return;
        }
        for (List<String> elite : eliteTraces) {
            if (elite.equals(trace)) {
                return;
            }
        }
        eliteTraces.add(new ArrayList<>(trace));
        if (eliteTraces.size() > 10) {
            eliteTraces.remove(0);
        }
    }

    static List<String> hillClimberNextTrace(String[] symbols) {
        if (hillClimberTrace == null) {
            hillClimberTrace        = generateRandomTrace(symbols);
            hillClimberDistance     = Double.MAX_VALUE;
            stepsWithoutImprovement = 0;
        }

        if (stepsWithoutImprovement >= STAGNATION_THRESHOLD) {
            totalRestarts++;
            long elapsed = (System.currentTimeMillis() - experimentStartTime) / 1000;
            int  errorsThisRun = uniqueErrors.size() - errorsAfterLastRestart;
            System.out.println("[RESTART #" + totalRestarts + "]"
                + "  elapsed=" + elapsed + "s"
                + "  branches=" + visitedBranches.size()
                + "  errors_since_last_restart=" + errorsThisRun
                + "  total_errors=" + uniqueErrors.size());

            hillClimberTrace        = pickRestartSeed(symbols);
            hillClimberDistance     = Double.MAX_VALUE;
            stepsWithoutImprovement = 0;
            errorsAfterLastRestart  = uniqueErrors.size();
        }

        List<String> bestMutation     = null;
        double       bestMutationScore = Double.MAX_VALUE;

        for (int i = 0; i < NUM_MUTATIONS; i++) {
            List<String> candidate = mutate(hillClimberTrace, symbols);
            double score = evaluateCandidate(candidate);
            if (score < bestMutationScore) {
                bestMutationScore = score;
                bestMutation     = candidate;
            }
        }

        if (bestMutation != null) {
            double candidateScore = evaluateCandidate(bestMutation);
            if (candidateScore < hillClimberDistance) {
                hillClimberTrace        = bestMutation;
                hillClimberDistance     = candidateScore;
                stepsWithoutImprovement = 0;
                recordEliteTrace(bestMutation);
            } else {
                stepsWithoutImprovement++;
            }
        } else {
            stepsWithoutImprovement++;
        }

        if (hillClimberTrace != null && !eliteTraces.contains(hillClimberTrace)) {
            recordEliteTrace(hillClimberTrace);
        }

        return hillClimberTrace;
    }


    public static void output(String out) {
        if (out != null && out.toLowerCase().contains("error")) {
            if (uniqueErrors.add(out.trim())) {
                long elapsed = (System.currentTimeMillis() - experimentStartTime) / 1000;
                System.out.println("[NEW ERROR] " + out.trim()
                    + "  |  total_errors=" + uniqueErrors.size()
                    + "  |  elapsed=" + elapsed + "s"
                    + "  |  branches=" + visitedBranches.size()
                    + "  |  restarts=" + totalRestarts);
            }
        } else {
            System.out.println(out);
        }
    }


    static void run() {
        experimentStartTime    = System.currentTimeMillis();
        errorsAfterLastRestart = 0;

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            long elapsed = (System.currentTimeMillis() - experimentStartTime) / 1000;
            System.out.println("=== SUMMARY (Task 3 - Hill Climber + Random Restarts) ===");
            System.out.println("Elapsed time (s):              " + elapsed);
            System.out.println("Total restarts triggered:      " + totalRestarts);
            System.out.println("Stagnation threshold (N):      " + STAGNATION_THRESHOLD);
            System.out.println("Unique branches visited:       " + visitedBranches.size());
            System.out.println("Max branches in a single trace:" + maxBranchesInATrace);
            System.out.println("Unique errors found:           " + uniqueErrors.size());
            uniqueErrors.forEach(e -> System.out.println("  " + e));
        }));

        initialize(DistanceTracker.inputSymbols);

        double initDist         = runTrace(currentTrace);
        hillClimberTrace        = new ArrayList<>(currentTrace);
        hillClimberDistance     = initDist;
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