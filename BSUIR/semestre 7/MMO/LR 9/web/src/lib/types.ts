export type SplitStats = {
  count: number;
  positive: number;
  positive_rate: number;
};

export type Experiment = {
  name: string;
  arch: string;
  params: {
    maxlen: number;
    emb_dim: number;
    units: number;
    learning_rate: number;
    batch_size: number;
    epochs: number;
  };
  trainable_params: number;
  seconds: number;
  best_epoch: number;
  best_val_accuracy: number;
  test: {
    loss: number;
    accuracy: number;
    precision: number;
    recall: number;
    f1: number;
    roc_auc: number;
  };
};

export type Summary = {
  seed: number;
  num_words: number;
  best_model: string;
  total_seconds: number;
  versions: {
    python: string;
    tensorflow: string;
    keras: string;
    numpy: string;
  };
  data: {
    train: SplitStats;
    val: SplitStats;
    test: SplitStats;
    lengths: {
      median: number;
      mean: number;
      max: number;
      share_longer_than_200: number;
    };
    total_reviews: number;
  };
  experiments: Experiment[];
  vanishing: {
    steps: number;
    vanilla_at_end: number;
    lstm_path_at_end: number;
  };
};
