package nl.tudelft.instrumentation.concolic;

import java.util.*;
import java.util.stream.Collectors;
import java.lang.reflect.Method;

import com.microsoft.z3.*;

/**
 * You should write your solution using this class.
 *
 * Z3 API: https://z3prover.github.io/api/html/classcom_1_1microsoft_1_1z3_1_1_context.html
 */
public class ConcolicExecutionLab {

    static Random r = new Random();
    static Boolean isFinished = false;
    static List<String> currentTrace;
    static int traceLength = 10;

    /** Traces produced by the SMT solver that may reach new branches. */
    static final Queue<List<String>> pendingTraces = new LinkedList<>();

    /** Branches (line:direction) for which the opposite direction is satisfiable. */
    static final Set<String> satisfiableBranches = new HashSet<>();

    /** Branches (line:direction) for which the opposite direction is unsatisfiable. */
    static final Set<String> unsatisfiableBranches = new HashSet<>();

    /** Opposite branches already queried on the current execution path. */
    static final Set<String> perRunTriedOpposite = new HashSet<>();

    /** Unique branches visited (line + direction). */
    static final Set<String> visitedBranches = new HashSet<>();

    /** Error codes found during fuzzing. */
    static final Set<Integer> foundErrorCodes = new HashSet<>();

    static long runStartMs = 0L;
    static long runDeadlineMs = System.currentTimeMillis()
            + Long.getLong("concolic.timeLimitMs", 5 * 60 * 1000L);

    static void initialize(String[] inputSymbols) {
        currentTrace = generateRandomTrace(inputSymbols);
    }

    static MyVar createVar(String name, Expr value, Sort s) {
        Context c = PathTracker.ctx;
        Expr z3var = c.mkConst(c.mkSymbol(name + "_" + PathTracker.z3counter++), s);
        PathTracker.addToModel(c.mkEq(z3var, value));
        return new MyVar(z3var, name);
    }

    static MyVar createInput(String name, Expr value, Sort s) {
        Context c = PathTracker.ctx;
        Expr z3var = c.mkConst(c.mkSymbol(name + "_" + PathTracker.z3counter++), s);

        BoolExpr constraint = c.mkFalse();
        for (String input : PathTracker.inputSymbols) {
            constraint = c.mkOr(c.mkEq(z3var, c.mkString(input)), constraint);
        }
        PathTracker.addToModel(constraint);

        MyVar inputVar = new MyVar(z3var, name);
        PathTracker.inputs.add(inputVar);
        return inputVar;
    }

    static MyVar createBoolExpr(BoolExpr var, String operator) {
        Context c = PathTracker.ctx;
        if (operator.equals("!")) {
            return new MyVar(c.mkNot(var));
        }
        return new MyVar(c.mkFalse());
    }

    static MyVar createBoolExpr(BoolExpr left_var, BoolExpr right_var, String operator) {
        Context c = PathTracker.ctx;
        switch (operator) {
            case "&":
            case "&&":
                return new MyVar(c.mkAnd(left_var, right_var));
            case "|":
            case "||":
                return new MyVar(c.mkOr(left_var, right_var));
            default:
                return new MyVar(c.mkFalse());
        }
    }

    static MyVar createIntExpr(IntExpr var, String operator) {
        Context c = PathTracker.ctx;
        if (operator.equals("+")) {
            return new MyVar(var);
        }
        if (operator.equals("-")) {
            return new MyVar(c.mkUnaryMinus(var));
        }
        return new MyVar(c.mkFalse());
    }

    static MyVar createIntExpr(IntExpr left_var, IntExpr right_var, String operator) {
        Context c = PathTracker.ctx;
        switch (operator) {
            case "+":
                return new MyVar(c.mkAdd(left_var, right_var));
            case "-":
                return new MyVar(c.mkSub(left_var, right_var));
            case "/":
                return new MyVar(c.mkDiv(left_var, right_var));
            case "*":
                return new MyVar(c.mkMul(left_var, right_var));
            case "%":
                return new MyVar(c.mkMod(left_var, right_var));
            case "^":
                return new MyVar(c.mkBV2Int(
                        c.mkBVXOR(c.mkInt2BV(32, left_var), c.mkInt2BV(32, right_var)), true));
            case "==":
                return new MyVar(c.mkEq(left_var, right_var));
            case "!=":
                return new MyVar(c.mkDistinct(left_var, right_var));
            case "<=":
                return new MyVar(c.mkLe(left_var, right_var));
            case "<":
                return new MyVar(c.mkLt(left_var, right_var));
            case ">=":
                return new MyVar(c.mkGe(left_var, right_var));
            case ">":
                return new MyVar(c.mkGt(left_var, right_var));
            default:
                return new MyVar(c.mkFalse());
        }
    }

    static MyVar createStringExpr(SeqExpr left_var, SeqExpr right_var, String operator) {
        Context c = PathTracker.ctx;
        if (operator.equals("==")) {
            return new MyVar(c.mkEq(left_var, right_var));
        }
        return new MyVar(c.mkFalse());
    }

    static void assign(MyVar var, String name, Expr value, Sort s) {
        Context c = PathTracker.ctx;
        Expr z3var = c.mkConst(c.mkSymbol(name + "_" + PathTracker.z3counter++), s);
        PathTracker.addToModel(c.mkEq(z3var, value));
        var.z3var = z3var;
    }

    static void encounteredNewBranch(MyVar condition, boolean value, int line_nr) {
        Context c = PathTracker.ctx;
        BoolExpr cond = (BoolExpr) condition.z3var;

        String branchId = line_nr + ":" + value;
        String oppositeId = line_nr + ":" + !value;
        visitedBranches.add(branchId);

        // Query the opposite branch BEFORE adding the taken branch to the path
        // constraint, so the solver does not see a contradiction.
        if (!perRunTriedOpposite.contains(oppositeId)) {
            perRunTriedOpposite.add(oppositeId);
            BoolExpr opposite = value ? c.mkNot(cond) : cond;
            Status status = solveStatusCompat(opposite, false);
            if (status == Status.SATISFIABLE) {
                satisfiableBranches.add(oppositeId);
            } else if (status == Status.UNSATISFIABLE) {
                unsatisfiableBranches.add(oppositeId);
            }
        }

        // Now record the taken branch in the path constraint.
        BoolExpr taken = value ? cond : c.mkNot(cond);
        PathTracker.addToBranches(taken);
    }

    static Status solveStatusCompat(BoolExpr condition, boolean printModel) {
        try {
            Method solve = PathTracker.class.getMethod("solve", BoolExpr.class, boolean.class);
            Object result = solve.invoke(null, condition, printModel);
            if (result instanceof Status) {
                return (Status) result;
            }
            // Older PathTracker APIs return void; we still executed solve.
            return null;
        } catch (Exception ignored) {
            return null;
        }
    }

    static String sanitizeInput(String raw) {
        String value = raw.replaceAll("\"", "").trim();
        for (String symbol : PathTracker.inputSymbols) {
            if (symbol.equals(value)) {
                return symbol;
            }
        }
        return PathTracker.inputSymbols[r.nextInt(PathTracker.inputSymbols.length)];
    }

    static void newSatisfiableInput(LinkedList<String> new_inputs) {
        List<String> trimmed_new_inputs = new_inputs.stream()
                .map(ConcolicExecutionLab::sanitizeInput)
                .collect(Collectors.toList());

        List<String> trace = padTrace(trimmed_new_inputs);
        if (!pendingTraces.contains(trace)) {
            pendingTraces.add(trace);
        }
    }

    static List<String> padTrace(List<String> trace) {
        if (trace.size() >= traceLength) {
            return new ArrayList<>(trace.subList(0, traceLength));
        }
        List<String> padded = new ArrayList<>(trace);
        List<String> seed = currentTrace != null && !currentTrace.isEmpty()
                ? currentTrace
                : Arrays.asList(PathTracker.inputSymbols);
        int i = 0;
        while (padded.size() < traceLength) {
            padded.add(seed.get(i % seed.size()));
            i++;
        }
        return padded;
    }

    static List<String> fuzz(String[] inputSymbols) {
        if (!pendingTraces.isEmpty()) {
            return new ArrayList<>(pendingTraces.poll());
        }

        if (currentTrace != null && !currentTrace.isEmpty() && r.nextDouble() < 0.5) {
            List<String> mutated = new ArrayList<>(currentTrace);
            int index = r.nextInt(mutated.size());
            mutated.set(index, inputSymbols[r.nextInt(inputSymbols.length)]);
            return mutated;
        }

        return generateRandomTrace(inputSymbols);
    }

    static List<String> generateRandomTrace(String[] symbols) {
        ArrayList<String> trace = new ArrayList<>();
        for (int i = 0; i < traceLength; i++) {
            trace.add(symbols[r.nextInt(symbols.length)]);
        }
        return trace;
    }

    static void run() {
        initialize(PathTracker.inputSymbols);
        runStartMs = System.currentTimeMillis();
        long deadline = runDeadlineMs;

        while (!isFinished && System.currentTimeMillis() < deadline) {
            PathTracker.reset();
            perRunTriedOpposite.clear();

            if (currentTrace == null) {
                currentTrace = fuzz(PathTracker.inputSymbols);
            }

            PathTracker.runNextFuzzedSequence(currentTrace.toArray(new String[0]));
            currentTrace = fuzz(PathTracker.inputSymbols);
        }
        isFinished = true;
        long elapsedMs = System.currentTimeMillis() - runStartMs;
        System.out.printf(
                "CONCOLIC_SUMMARY branches=%d errors=%d sat_branches=%d unsat_branches=%d queued_traces=%d elapsed_ms=%d%n",
                visitedBranches.size(),
                foundErrorCodes.size(),
                satisfiableBranches.size(),
                unsatisfiableBranches.size(),
                pendingTraces.size(),
                elapsedMs);
        System.exit(0);
    }

    public static void output(String out) {
        int from = 0;
        while (true) {
            int idx = out.indexOf("error_", from);
            if (idx < 0) {
                break;
            }
            int start = idx + 6;
            int end = start;
            while (end < out.length() && Character.isDigit(out.charAt(end))) {
                end++;
            }
            if (end > start) {
                int code = Integer.parseInt(out.substring(start, end));
                foundErrorCodes.add(code);
                System.out.println("error_" + code);
            }
            from = idx + 6;
        }
    }

}
