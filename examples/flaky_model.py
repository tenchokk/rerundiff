"""A stand-in for a training script. Pass --seed to make it repeatable."""
import argparse
import csv
import random

parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int)
parser.add_argument("--out", default="predictions.csv")
args = parser.parse_args()

rng = random.Random(args.seed)
with open(args.out, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["id", "score", "label"])
    for i in range(200):
        score = 0.5 + 0.4 * ((i * 37) % 11 - 5) / 5 + rng.gauss(0, 0.02)
        writer.writerow([i, f"{score:.6f}", "spam" if score > 0.5 else "ham"])
