import fs from "node:fs";
import path from "node:path";

export const CONTENT = path.join(process.cwd(), "content");
export const ARTIFACTS = path.join(process.cwd(), "public", "lab");

export type HistoryRow = {
  epoch: number;
  train_loss: number;
  train_acc: number;
  val_loss: number;
  val_acc: number;
  lr: number;
  seconds: number;
};

export type ConfusionPair = {
  count: number;
  true: string;
  pred: string;
};

export type ModelReport = {
  name: string;
  title: string;
  notes: string;
  parameters: number;
  epochs: number;
  batch_size: number;
  lr: number;
  augment: boolean;
  cosine: boolean;
  best_epoch: number;
  best_val_acc: number;
  test_loss: number;
  test_acc: number;
  last_test_acc: number;
  recall_per_class: Record<string, number>;
  top_confusions: ConfusionPair[];
  history: HistoryRow[];
};

export type Part1 = {
  dataset: string;
  normalization: string;
  labels: string;
  loss: string;
  optimizer: string;
  val_size: number;
  seed: number;
  epochs: number;
  models: ModelReport[];
};

export type WeightRow = {
  optimizer: string;
  iteration: number;
  w0: number;
  w1: number;
};

export type Part2 = {
  implemented: string[];
  reference: string;
  iterations: number;
  quadratic: {
    lr: number;
    betas: number[];
    weight_decay: number;
    target: number[];
    hessian_diag: number[];
    weights: WeightRow[];
    final_loss: Record<string, number>;
  };
  spike: {
    spike_at: number;
    betas: number[];
    lr: number;
    final_effective_step_w0: Record<string, number>;
    effective_step_right_after_spike: Record<string, number>;
  };
  cnn: {
    batch: number;
    lr: number;
    weight_decay: Record<string, number>;
    watched_weight: string;
    initial_watched: number;
    final: Record<
      string,
      {
        loss: number;
        distance_from_init: number;
        watched_weight: number;
        conv_l2_from_init: number;
      }
    >;
    watched_at: Record<string, Record<string, number>>;
  };
};

export type Narrative = {
  lead: string;
  what_helped: string[];
  problems: string[];
  mnist: string;
  cifar100: string;
  imagenet: string;
  optimizers: string[];
};

function readJson<T>(name: string): T | null {
  const file = path.join(CONTENT, name);
  if (!fs.existsSync(file)) return null;
  return JSON.parse(fs.readFileSync(file, "utf8")) as T;
}

export function loadLab() {
  return {
    part1: readJson<Part1>("part1_summary.json"),
    part2: readJson<Part2>("part2_summary.json"),
    narrative: readJson<Narrative>("narrative.json"),
  };
}

export function hasFigure(name: string) {
  return fs.existsSync(path.join(ARTIFACTS, name));
}
