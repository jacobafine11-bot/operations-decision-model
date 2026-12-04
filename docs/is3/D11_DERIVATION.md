# D11: demand made of lumpy orders (compound Poisson) and the Panjer recursion

Whiteboard version, to work through by hand. Every step uses only algebra, sums, and derivatives.

## 1. The setup, in words

In one week a product gets N order lines. Lines arrive independently (the audit's critical check 1),
so N is Poisson with mean lam lines per week. Each line asks for X units, and X has its own
distribution taken from the product's history: f_j = P(X = j) for j = 1, 2, 3, ...
Week demand is

    D = X_1 + X_2 + ... + X_N      (D = 0 if N = 0)

## 2. Mean and variance (warm-up)

Condition on N. Given N = n, D is a sum of n independent X's, so E[D | N=n] = n E[X].
Average over N: **E[D] = E[N] E[X] = lam E[X].**

For the variance, use Var[D] = E[Var(D | N)] + Var(E[D | N]):
- Var(D | N=n) = n Var(X), so E[Var(D|N)] = lam Var(X)
- E[D | N] = N E[X], so Var(E[D|N]) = E[X]^2 Var(N) = lam E[X]^2 (Poisson: variance = mean)

Add: **Var[D] = lam (Var(X) + E[X]^2) = lam E[X^2].**

Check with the audit example: lam = 2.5 lines a week, sizes 1,1,2,4,12,12,24,100 equally likely.
E[X] = 156/8 = 19.5, E[X^2] = (1+1+4+16+144+144+576+10000)/8 = 1360.75.
So E[D] = 48.75 and Var[D] = 3401.9 (sd 58.3). The model's FFT gives exactly 48.75.

## 3. Why a bell curve is wrong here

A normal curve with mean 48.75 and sd 58.3 says demand below 0 has probability 20%. That's impossible.
It also spreads probability evenly on both sides of the mean, when the real shape is "usually small,
sometimes one huge line". That is why the IS2 warehouse and this company both overstock at an
80% target under the normal rule.

## 4. The probability generating function (pgf)

For a whole-number random variable Y, define G_Y(s) = E[s^Y] = sum over k of P(Y=k) s^k.
The coefficient of s^k is P(Y = k), so knowing G_Y means knowing the whole distribution.

Two facts you need:
- For a sum of independent variables, pgfs multiply: G_{X1+X2}(s) = G_X(s)^2.
- Poisson: G_N(s) = sum_n e^(-lam) lam^n s^n / n! = e^(-lam) e^(lam s) = **e^(lam (s - 1))**.

Now condition on N = n: E[s^D | N=n] = G_X(s)^n. Average over N:

    G_D(s) = sum_n P(N=n) G_X(s)^n = G_N(G_X(s)) = e^(lam (G_X(s) - 1))

## 5. The Panjer recursion (the original derivation step)

Differentiate G_D(s) = e^(lam (G_X(s) - 1)) with the chain rule:

    G_D'(s) = lam G_X'(s) G_D(s)

Write each side as a power series. With p_k = P(D = k) and f_j = P(X = j):
- Left side: G_D'(s) = sum_k k p_k s^(k-1)
- Right side: lam (sum_j j f_j s^(j-1)) (sum_i p_i s^i)

Match the coefficient of s^(k-1). On the right, the terms with j - 1 + i = k - 1 have i = k - j:

    k p_k = lam sum_{j=1..k} j f_j p_{k-j}

So, for k >= 1:

    **p_k = (lam / k) sum_{j=1..k} j f_j p_{k-j}**

and the starting value comes from s = 0: p_0 = G_D(0) = e^(lam (f_0 - 1)) = **e^(-lam)** (no line has 0 units, so f_0 = 0).

Each p_k uses only earlier p's, so the whole distribution follows from one loop.

## 6. A worked example small enough to do by hand

lam = 1 line a week. A line is 1 unit with probability 0.5 or 3 units with probability 0.5.

- p_0 = e^-1 = 0.3679
- p_1 = (1/1)(1 x 0.5 x p_0) = 0.1839
- p_2 = (1/2)(1 x 0.5 x p_1) = 0.0460      (j = 3 needs p_{-1}, which is 0)
- p_3 = (1/3)(1 x 0.5 x p_2 + 3 x 0.5 x p_0) = (0.0230 + 0.5518)/3 = 0.1916
- p_4 = (1/4)(1 x 0.5 x p_3 + 3 x 0.5 x p_1) = (0.0958 + 0.2759)/4 = 0.0929

Cumulative: P(D <= 0) = 0.368, <= 1: 0.552, <= 2: 0.598, <= 3: 0.789, <= 4: 0.882.
For a 80% target the stock level is S = 4 (since 3 only reaches 78.9%), and the stock actually
delivers 88.2%. This is the whole-number overshoot that the pre-registration's "predicted coverage"
accounts for.

The bell-curve rule here: mean = 2, sd = sqrt(1 x (0.5 x 1 + 0.5 x 9)) = sqrt(5) = 2.236,
S = 2 + 0.842 x 2.236 = 3.88, so 4. Same answer in this tiny case. The rules split apart when the
size distribution has a long tail, like the real data.

Check your hand numbers against the code:
`python -c "import sys; sys.path.insert(0,'model'); import compound as C, numpy as np; print(C.pmf_panjer(1.0, np.array([0,0.5,0,0.5]), 4))"`

## 7. Choosing S

For a no-stockout target tau: **S = the smallest whole number with P(D <= S) >= tau.**
For costs (h per unit left over, p per unit short): the same rule with tau = p / (p + h), the
critical ratio from D5. The proof in D5 used only "raise S while the chance of needing one more unit
is worth it", which holds for any distribution, so it carries over unchanged.

## 8. How it was checked (106/106)

1. Every size equal to 1 makes D Poisson: quantiles match a statistics library exactly.
2. Sizes with a logarithmic distribution make D negative binomial, a textbook identity: matches to 1e-16.
3. A completely different method (FFT of the pgf) gives the same distribution to 1e-16.
4. 400,000 simulated weeks agree with the exact P(D <= S) within sampling error.
5. On real data (pre-registered, run once): 6 of 6 criteria passed. See D11_RESULTS.md.

## Sources to cite

- Panjer, H. H. (1981). Recursive evaluation of a family of compound distributions. *ASTIN Bulletin, 12*(1), 22-26. https://doi.org/10.1017/S0515036100006796 (verify)
- Syntetos, A. A., & Boylan, J. E. (2005). The accuracy of intermittent demand estimates. *International Journal of Forecasting, 21*(2), 303-314. https://doi.org/10.1016/j.ijforecast.2004.10.001 (verify)
- Snyder & Shen (2019), already in the sources log: newsvendor with general demand.
