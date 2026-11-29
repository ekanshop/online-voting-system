def simple_interest(principal, rate, time): return (principal * rate * time) / 100

p, r, t = 1000, 5, 2
si = simple_interest(p, r, t)
print(f"Simple Interest for P={p}, R={r}%, T={t} years is {si}")
