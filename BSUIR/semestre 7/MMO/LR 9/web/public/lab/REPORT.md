# Лабораторная работа 9. Рекуррентные нейронные сети

Классификация тональности отзывов IMDB: SimpleRNN, LSTM и GRU.

Цель — собрать бинарный классификатор на 50 000 отзывов, сравнить базовую RNN с LSTM и GRU, измерить accuracy, precision, recall и F1, проверить длину последовательности, размер эмбеддинга, шаг обучения и размер батча, и отдельно разобрать затухание градиента.

Прогон: TensorFlow 2.21.0, Keras 3.15.1, сиды весов `42`. Обучение на CPU, суммарно 16.6 мин.

## 1. Загрузка и предобработка данных

Взяты стандартные отзывы IMDB из `keras.datasets.imdb`: 25 000 обучающих и 25 000 тестовых, метка 0 — отрицательный отзыв, 1 — положительный. Из обучающей части случайно (seed 42) отделена валидация 5000 отзывов, в обучении осталось 20000. Тест 25 000 не участвует в выборе эпохи.

| Часть | Отзывов | Доля положительных |
| --- | ---: | ---: |
| Обучение | 20000 | 50.0% |
| Валидация | 5000 | 50.0% |
| Тест | 25000 | 50.0% |

Словарь ограничен 10000 самыми частыми словами. Редкое слово и неизвестный токен получают индекс 2 (`<OOV>`). Индекс 0 — padding, 1 — служебный старт последовательности: так устроен датасет Keras, ранг слова сдвинут на +3.

Длина отзыва в токенах: медиана 176, среднее 235, 90-й перцентиль 457, максимум 2494. Длиннее 80 токенов — 92.0% отзывов, длиннее 200 — 41.9%, длиннее 400 — 13.3%. Последовательности дополняются нулями или обрезаются до фиксированной длины. Обрезка идёт с начала (`truncating='pre'`), хвост сохраняется: в отзыве итог чаще стоит в конце. Эмбеддинг обучается вместе с классификатором, готовых векторов word2vec нет — это слой `Embedding`.

Пример того, что реально видит сеть (уже после словаря Keras):

> it seems that the intention of the film was to show the aggressive <OOV> like character of russians or at least of those russians able to travel outside their big country that it is too easy to rob a bank in england and that british police is so <OOV> that it cannot find the person who robbed the bank even when these subjects are leaving the country by air in addition nicole kidman and the supposed russian colleagues spoke

## 2. Модель

Каркас один. От эксперимента к эксперименту меняется только названный фактор.

```text
Input (maxlen,)
  → Embedding(10 000, emb_dim, mask_zero=True)
  → SpatialDropout1D(0.3)
  → SimpleRNN | LSTM | GRU  (units, recurrent_initializer)
  → Dropout(0.3)
  → Dense(1, sigmoid)
```

`mask_zero` выключает шаги паддинга, чтобы нули не становились «словами». `SpatialDropout1D` выкидывает весь канал эмбеддинга на всех позициях, а не случайные координаты: так регулярнее для последовательности. Выход — один логит с сигмоидой, порог класса 0.5.

SimpleRNN на шаге t считает `h_t = tanh(W_x x_t + W_h h_{t-1} + b)` и отдаёт наружу только последнее состояние. LSTM добавляет ячейку `c_t = f_t ⊙ c_{t-1} + i_t ⊙ g_t`: путь через forget gate аддитивный, градиент не обязан проходить через tanh на каждом шаге. GRU сжимает ту же идею в два гейта, update и reset, без отдельной ячейки.

## 3. Обучение

Функция потерь — binary cross-entropy, оптимизатор — Adam. Базовый шаг обучения 10⁻³, размер батча 128, пять эпох. После каждой эпохи считается accuracy на валидации. В тест идёт чекпоинт лучшей валидационной эпохи, а не автоматически последняя: кривые ниже показывают все пять эпох, в том числе те, где модель уже переучивается.

| Эксперимент | Архитектура | maxlen | emb | units | lr | batch | Лучшая эпоха | Время | Параметры |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `simple_rnn` | rnn | 200 | 64 | 64 | 0.001 | 128 | 4 | 37 с | 648,321 |
| `lstm` | lstm | 200 | 64 | 64 | 0.001 | 128 | 4 | 78 с | 673,089 |
| `gru` | gru | 200 | 64 | 64 | 0.001 | 128 | 4 | 90 с | 665,025 |
| `simple_rnn_len80` | rnn | 80 | 64 | 64 | 0.001 | 128 | 5 | 18 с | 648,321 |
| `lstm_len80` | lstm | 80 | 64 | 64 | 0.001 | 128 | 2 | 34 с | 673,089 |
| `simple_rnn_len400` | rnn | 400 | 64 | 64 | 0.001 | 128 | 3 | 74 с | 648,321 |
| `lstm_len400` | lstm | 400 | 64 | 64 | 0.001 | 128 | 4 | 2.9 мин | 673,089 |
| `lstm_emb16` | lstm | 200 | 16 | 64 | 0.001 | 128 | 3 | 71 с | 180,801 |
| `lstm_emb128` | lstm | 200 | 128 | 64 | 0.001 | 128 | 4 | 1.8 мин | 1,329,473 |
| `lstm_lr_1e4` | lstm | 200 | 64 | 64 | 0.0001 | 128 | 5 | 82 с | 673,089 |
| `lstm_bs64` | lstm | 200 | 64 | 64 | 0.001 | 64 | 3 | 1.8 мин | 673,089 |
| `lstm_bs256` | lstm | 200 | 64 | 64 | 0.001 | 256 | 4 | 87 с | 673,089 |
| `simple_rnn_glorot` | rnn | 200 | 64 | 64 | 0.001 | 128 | 4 | 39 с | 648,321 |

Контроль переобучения. `simple_rnn` расходится: к последней эпохе обучение выше валидации на 0.152, в тест взята эпоха 4. `lstm` расходится: к последней эпохе обучение выше валидации на 0.068, в тест взята эпоха 4. `gru` расходится: к последней эпохе обучение выше валидации на 0.065, в тест взята эпоха 4.

## 4. Оценка качества

Метрики считаются на отложенных 25 000 отзывах при пороге 0.5. Precision, recall и F1 — для положительного класса. Accuracy здесь уместна: классы почти равны, но одной её недостаточно, поэтому рядом F1. ROC-AUC добавлен как порог-независимая проверка и в задании не требуется.

| Модель | Accuracy | Precision | Recall | F1 | ROC-AUC | Loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `simple_rnn` | 0.799 | 0.794 | 0.806 | 0.800 | 0.874 | 0.474 |
| `lstm` | 0.859 | 0.879 | 0.833 | 0.855 | 0.935 | 0.337 |
| `gru` | 0.864 | 0.862 | 0.865 | 0.864 | 0.938 | 0.369 |
| `simple_rnn_len80` | 0.818 | 0.807 | 0.835 | 0.821 | 0.890 | 0.539 |
| `lstm_len80` | 0.834 | 0.840 | 0.825 | 0.833 | 0.915 | 0.389 |
| `simple_rnn_len400` | 0.843 | 0.841 | 0.846 | 0.843 | 0.907 | 0.390 |
| `lstm_len400` | 0.870 | 0.893 | 0.841 | 0.866 | 0.941 | 0.340 |
| `lstm_emb16` | 0.867 | 0.890 | 0.837 | 0.863 | 0.943 | 0.313 |
| `lstm_emb128` | 0.864 | 0.855 | 0.877 | 0.866 | 0.934 | 0.343 |
| `lstm_lr_1e4` | 0.873 | 0.887 | 0.854 | 0.870 | 0.944 | 0.326 |
| `lstm_bs64` | 0.866 | 0.869 | 0.864 | 0.866 | 0.938 | 0.327 |
| `lstm_bs256` | 0.868 | 0.865 | 0.872 | 0.868 | 0.942 | 0.338 |
| `simple_rnn_glorot` | 0.814 | 0.826 | 0.794 | 0.810 | 0.884 | 0.435 |

![Loss и accuracy по эпохам для SimpleRNN, LSTM и GRU](outputs/plots/curves_architectures.png)

![Матрицы ошибок на тесте](outputs/plots/confusion.png)

![Сравнение тестовых метрик](outputs/plots/metrics_bars.png)

При общих гиперпараметрах лучший F1 у `gru` (0.864), затем `lstm` (0.855) и `simple_rnn` (0.800). Разрыв между краями — 0.064 по F1. simple_rnn к 5-й эпохе: train accuracy 0.953, val accuracy 0.801 (разрыв 0.152). lstm к 5-й эпохе: train accuracy 0.938, val accuracy 0.870 (разрыв 0.068). gru к 5-й эпохе: train accuracy 0.933, val accuracy 0.868 (разрыв 0.065).. Сплошные и пунктирные кривые на графике — обучение и валидация. Если валидационный loss перестаёт падать раньше accuracy, эпоха для теста берётся по accuracy, это записано в столбце «лучшая эпоха».

### Ошибки классификации

Разбор сделан по модели `lstm_bs256` — у неё лучшая accuracy на валидации (0.887), поэтому именно её веса стоят в интерактивной проверке. На тесте у неё 1702 ложных положительных и 1603 ложных отрицательных.

### Ложные положительные: отрицательный отзыв признан положительным

- Истина: отрицательный. P(positive) = 0.999. Ошибка уверенная: вероятность далеко от порога. В отрицательном отзыве есть положительные слова. Так выглядит сарказм, пересказ чужого восторга или контраст «начало хорошее, конец нет». В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > the main lead kent is wonderful the cinematography and direction excellent and the script hugely entertaining and thought provoking with some nice set ups and witty dialogue the ending was a bit sudden with no conclusion given to characters and events once the finale came to its gripping end but perhaps that's what the filmmakers were going for it certainly did make the movie more unsettling i did like the fact that the main character never came to terms with his mother on screen it leaves you w

- Истина: отрицательный. P(positive) = 0.998. Ошибка уверенная: вероятность далеко от порога. В отрицательном отзыве есть положительные слова. Так выглядит сарказм, пересказ чужого восторга или контраст «начало хорошее, конец нет». В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > roughly and brought to our screens phillip alan mrs jones vienna then in 1980 the film version hit the cinemas now when it did sadly richard beckinsale had passed away was replaced by only when i laugh actor chris i myself felt this gave the film a different feel i would have preferred if it wasn't shot as richard was a key character thats like having the <OOV> film without or <OOV> the film did have some classics moments definitely but it felt a bit de <OOV> <OOV> many parts were seen before in

- Истина: отрицательный. P(positive) = 0.997. Ошибка уверенная: вероятность далеко от порога. В отрицательном отзыве есть положительные слова. Так выглядит сарказм, пересказ чужого восторга или контраст «начало хорошее, конец нет». В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга.

  > this movie was pure genius john waters is brilliant it is hilarious and i am not sick of it even after seeing it about 20 times since i bought it a few months ago the acting is great although <OOV> lake could have been better and johnny <OOV> is magnificent he is such a beautiful man and a very talented actor and seeing most of <OOV> movies this is probably my favorite i give it 9 5 10 rent it today

- Истина: отрицательный. P(positive) = 0.500. Вероятность рядом с порогом 0.5, решение неустойчивое. В отрицательном отзыве есть положительные слова. Так выглядит сарказм, пересказ чужого восторга или контраст «начало хорошее, конец нет». В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга.

  > i didn't like watching <OOV> compared to other star <OOV> even enterprise but i didn't like <OOV> 5 and now i know why they are the same show i just read the old news that paramount stole the idea from the creator of <OOV> 5 but they chose not to sue for a reason i don't know or care but seeing as a star trek series is based off another even <OOV> show is just to much to bare now i will <OOV> anyone who even mentions the <OOV> when talking about the series original <OOV> and voyager are my favor

- Истина: отрицательный. P(positive) = 0.500. Вероятность рядом с порогом 0.5, решение неустойчивое. В отрицательном отзыве есть положительные слова. Так выглядит сарказм, пересказ чужого восторга или контраст «начало хорошее, конец нет». В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга.

  > my <OOV> childhood memories have kept the echo of the cult <OOV> of in the french 60's so i was eager to see the big screen adaptation i should have kept my money and gone for a <OOV> in the <OOV> the idea of the scenario is still very apt and interesting the of le <OOV> but the adaptation is ridiculous the dialogues hesitate <OOV> between french irony and serious american business without achieving neither but not without sounding <OOV> acting leaves somehow to be desired and special effects ar

- Истина: отрицательный. P(positive) = 0.995. Ошибка уверенная: вероятность далеко от порога. В отрицательном отзыве есть положительные слова. Так выглядит сарказм, пересказ чужого восторга или контраст «начало хорошее, конец нет». В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > you keep in mind that the production of this movie was a <OOV> <OOV> and not intended as a serious release it is actually surprising how not absolutely horrible it is i even liked the theme music and if ever a flick cried out for a treatment by joel or mike and the mst3k <OOV> this is it watch this with a bunch of smart ass wise <OOV> and you're in for a good time have a <OOV> <OOV> up some large <OOV> and enjoy of course <OOV> a copy requires buying a <OOV> or <OOV> it as but if you're here on 

### Ложные отрицательные: положительный отзыв признан отрицательным

- Истина: положительный. P(positive) = 0.006. Ошибка уверенная: вероятность далеко от порога. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга.

  > the curse of monkey island released <OOV> 6 years after the success of monkey island 2 you would think with monkey island <OOV> <OOV> ending that it would finish monkey island once and for all but it all turned out to be a trick to lure into <OOV> but enough about that the whole <OOV> of this is that monkey island has returned and the voices are just <OOV> if were to make a movie cartoon of monkey island this would probably be what it would look like and sound like it's plot is real good and eve

- Истина: положительный. P(positive) = 0.006. Ошибка уверенная: вероятность далеко от порога. В положительном отзыве есть отрицательная лексика: оговорка, сравнение с плохим фильмом или мрачный сюжет, который модель принимает за оценку. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга.

  > black <OOV> can't be there's a documentary dark end of the street about s f street <OOV> and b t abuse not bad quite heavy in wasted there's this stuff that looks like coke but should be something else no big deal black <OOV> can't be there's a documentary dark end of the street about s f street <OOV> and b t abuse not bad quite heavy in wasted there's this stuff that looks like coke but should be something else no big deal black <OOV> can't be there's a documentary dark end of the street about 

- Истина: положительный. P(positive) = 0.006. Ошибка уверенная: вероятность далеко от порога. В положительном отзыве есть отрицательная лексика: оговорка, сравнение с плохим фильмом или мрачный сюжет, который модель принимает за оценку. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > my sisters and my cousin female forced me to see this chick movie its not the kind of movie i would prefer to see but it really wasn't that bad i wouldn't want to see this movie but after watching it i couldn't say it was bad just not my kind of film it was very accurate in acting out what woman really talk about and do in certain situations as a guy i wasn't too amused by the jokes but man the women sure were they related to the movie and yeah it was funny to see themselves on the big screen oh

- Истина: положительный. P(positive) = 0.500. Вероятность рядом с порогом 0.5, решение неустойчивое. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > in a godzilla suit running rampant across an entire model of mark <OOV> barely recognizable as rather unhinged pops 's <OOV> <OOV> being chased by deranged <OOV> <OOV> wishing to perform first aid george a victim of toxic <OOV> bruce <OOV> nutty uncle <OOV> increasing insanity every time he tries to better his chances to win 1 million dollars from a radio show and the wonderful <OOV> bird as <OOV> grandma who actually bills the group after a meal jeremy <OOV> as you guessed it a <OOV> jerk who a

- Истина: положительный. P(positive) = 0.499. Вероятность рядом с порогом 0.5, решение неустойчивое. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > i saw this movie when it first came out patty didn't want to be separated from her siblings however the juvenile justice system don't care when patty looked at the case file the judge sent her to a juvenile <OOV> facility he claimed she <OOV> the rules of <OOV> by looking at private files she just wanted her family together i couldn't blame her the parents were not even fit parents one of the smaller children had to have a <OOV> the father stopped and let them off he drove off him and left the c

- Истина: положительный. P(positive) = 0.007. Ошибка уверенная: вероятность далеко от порога. В положительном отзыве есть отрицательная лексика: оговорка, сравнение с плохим фильмом или мрачный сюжет, который модель принимает за оценку. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > his performance doesn't imitate the quiet stoic <OOV> of the original movie all i can say is blame because is the one who both in the moon novel and now the miniseries turned <OOV> from socially inept awkward but natural leader into some <OOV> character whose lines are just dull and whose character motivations are only clear if you've seen them portrayed far more adequately in the sequel still it's the cast that <OOV> in moon to the degree that i left the miniseries with that same feeling of mel

Отдельно отмечены отзывы, где базовая SimpleRNN ошиблась, а LSTM нет: таких 2829. Это не доказательство затухания само по себе (LSTM просто мощнее), но видно, на каких текстах гейтам есть что сохранять.

### SimpleRNN ошиблась, LSTM ответила верно

- Истина: положительный. P(positive) = 0.769. Вероятности: SimpleRNN 0.003, LSTM 0.769. LSTM отвечает верно с вероятностью 0.77, SimpleRNN — 0.00. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > film itself overall is to use the phrase everyone else does and it's very reminiscent of films like life of brian appearances from <OOV> and edward were welcome but <OOV> <OOV> line hello <OOV> <OOV> me up more than anything said by them <OOV> probably my favourite <OOV> character after <OOV> and edward it's got quite a poignant ending with one of the main character being killed off and i can only hope this is not the last on screen <OOV> venture with <OOV> mentioning the possibility of another 

- Истина: отрицательный. P(positive) = 0.265. Вероятности: SimpleRNN 0.995, LSTM 0.265. LSTM отвечает верно с вероятностью 0.26, SimpleRNN — 0.99. В отрицательном отзыве есть положительные слова. Так выглядит сарказм, пересказ чужого восторга или контраст «начало хорошее, конец нет».

  > this movie is one big stereotype the acting except <OOV> harrison is awful and the horrid script only make things worse i must agree with another review that the local characters sound ridiculous as a matter of fact so do the <OOV> characters 3 stars out of 10 for 1 <OOV> 2 harrison 3 surf scenes 1 2 out of watch <OOV> summer and or beyond paradise for hawaii done right especially <OOV> which i found to be entertaining and brilliant

- Истина: отрицательный. P(positive) = 0.296. Вероятности: SimpleRNN 0.993, LSTM 0.296. LSTM отвечает верно с вероятностью 0.30, SimpleRNN — 0.99. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > on us and goodbye norma jean the <OOV> <OOV> horror is a <OOV> to say the least <OOV> the fact that <OOV> <OOV> is extremely long and narrow larry filmed this <OOV> on a wide and round california lake early on the film boasts some dazzling for the budget underwater photography and creates some atmosphere in spite of itself then it <OOV> into <OOV> dialogue <OOV> by no name actors with <OOV> scottish accents not to mention a soundtrack that will do nothing for the much <OOV> <OOV> at one point <O

- Истина: положительный. P(positive) = 0.884. Вероятности: SimpleRNN 0.008, LSTM 0.884. Обе сети уверены и смотрят в разные стороны: SimpleRNN 0.01, LSTM 0.88. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > and there are not many in cinema history <OOV> seems to be a bit of a hope hope in mankind and in life but to say only that may be naive <OOV> could find the right way to tell the story of that <OOV> judge and the but wise model perhaps that old and disappointing love affair will not be repeated there's the new couple with the young judge after the accident but what to say about this master of the camera you can't miss a second of the movie because you have to watch every and each one of those f

- Истина: отрицательный. P(positive) = 0.189. Вероятности: SimpleRNN 0.991, LSTM 0.189. LSTM отвечает верно с вероятностью 0.19, SimpleRNN — 0.99. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга. Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.

  > explanation that they were not on the list of those to be killed as though every other innocent <OOV> he shot was i have always used independence day as the hallmark of a truly awful film us president jet plane and beats off aliens ha ha and this effort runs it close for such an implausible film angels and demons contains a remarkable number of predictable incidents who didn't laugh <OOV> when the assassin went to get his reward in the <OOV> i felt like shouting you are going to be blown up who 

- Истина: отрицательный. P(positive) = 0.113. Вероятности: SimpleRNN 0.990, LSTM 0.113. Обе сети уверены и смотрят в разные стороны: SimpleRNN 0.99, LSTM 0.11. В тексте есть отрицание. Частица и слово, к которому она относится, могут стоять далеко друг от друга.

  > very simply they are all the <OOV> episodes and not the original uncut <OOV> nbc episodes it is not the complete first season all <OOV> are edited to <OOV> to 21 00 for <OOV> meaning jokes are cut an extra commercial fade is included all of the harvey <OOV> <OOV> are not here very poorly done shame on a series i've been waiting for if you're a true die hard mama fan don't buy this and go to http com web main help <OOV> service and send them comments on why we're unhappy on this butcher job to a 

По выбранным примерам ошибки собираются в несколько повторяющихся типов: сарказм и контраст, где полярные слова спорят друг с другом; отрицание, которое надо связать с оценкой, а не с ближайшим прилагательным; обрезка и дальний контекст. Это ограничение однослойной рекуррентной сети с эмбеддингом, обученным с нуля, а не случайный шум метрик.

## 5. Эксперименты и гиперпараметры

Длина входа. F1 SimpleRNN: 80 → 0.821, 200 → 0.800, 400 → 0.843. F1 LSTM: 80 → 0.833, 200 → 0.855, 400 → 0.866. У SimpleRNN F1 к длине 400 растёт, а не обваливается. На этом горизонте, с ортогональной инициализацией и маской паддинга, произведение якобианов ещё не обнуляет обучение: дополнительный контекст полезнее потерь от затухания. Отставание от LSTM при той же длине остаётся, но списывать его только на исчезнувший градиент нельзя: у LSTM на каждом шаге больше параметров. Численная схема в разделе 7 показывает горизонт, на котором произведение уже умерло бы. LSTM выигрывает от более длинного входа: дополнительные токены несут оценку, и гейты её не теряют.

![F1 против длины входа для SimpleRNN и LSTM](outputs/plots/sequence_length.png)

Размер эмбеддинга LSTM. F1 при 16 / 64 / 128: 0.863 / 0.855 / 0.866. Лучший из трёх — 128. Разброс меньше двух сотых F1: на 20 000 отзывов ширина эмбеддинга в этом диапазоне почти не двигает качество. Архитектура рекуррентного слоя важнее размера вектора слова.

Learning rate. Adam со шагом 10⁻³ даёт F1 0.855 (лучшая val accuracy 0.879 на эпохе 4), шаг 10⁻⁴ — F1 0.870 (лучшая val accuracy 0.882 на эпохе 5). Меньший шаг за пять эпох не отстал. Базовый Adam чаще проходит пик валидации и к пятой эпохе уже переучивается, а 10⁻⁴ всё ещё поднимается. Это довод учить дольше с маленьким шагом, а не признак того, что 10⁻³ не подходит к задаче. Размер батча при том же числе эпох (не шагов): batch 64 → F1 0.866, batch 128 → F1 0.855, batch 256 → F1 0.868. Меньший батч делает больше обновлений за эпоху и шумнее оценивает градиент, больший — устойчивее, но за пять эпох успевает меньше шагов. Разница на IMDB обычно единицы процентов, не смена архитектуры.

![Размер эмбеддинга, шаг обучения и размер батча](outputs/plots/hyperparams.png)

Инициализация SimpleRNN. Ортогональная рекуррентная матрица: F1 0.800. Glorot: F1 0.810. Итог: Glorot выше (Δ = -0.010). Ортогональность страхует линейную часть шага. Насыщение tanh она не отменяет, поэтому ждать от одной инициализации паритета с LSTM не стоит.

![Ортогональная инициализация рекуррентной матрицы против Glorot](outputs/plots/initializer.png)

## 6. Выводы

На одинаковом бюджете (пять эпох, maxlen 200, эмбеддинг 64, 64 блока, dropout 0.3, Adam 10⁻³) сильнее остальных `gru` с F1 0.864. Цифры: SimpleRNN 0.800, LSTM 0.855, GRU 0.864. Параметров: SimpleRNN 648,321, LSTM 673,089, GRU 665,025. Почти все веса — общий эмбеддинг 10 000×64. Добавка LSTM сидит в четырёх гейтах, не в более глубоком стеке. Плюс около 0.06 F1 при такой добавке — эффект блока с памятью. На длинах 80–400 это не коллапс SimpleRNN: она тоже учится, см. раздел 5.

Модель для демо выбрана по валидации: `lstm_bs256`, val accuracy 0.887, тестовый F1 0.868, accuracy 0.868, precision 0.865, recall 0.872. Обучаемых параметров у неё 673,089, обучение заняло 87 с.

Ошибки, которые остаются, в основном не про «мало эпох». Это сарказм и контраст (положительные слова в отрицательном отзыве), отрицание на длинной дистанции, пересказ мрачного сюжета в хвалебном отзыве и обрезка начала. Эмбеддинг, обученный с нуля на 20 000 отзывах, плохо переносит редкие имена и иронию. Порог 0.5 на сбалансированных классах разумен; двигать его есть смысл только при другой цене ошибок.

Суммарное время всех конфигураций — 16.6 мин на CPU. Узкое место — последовательный шаг по токенам, а не чтение датасета. Дольше всех шёл `lstm_len400`: 2.9 мин. SimpleRNN на том же maxlen дешевле LSTM: в ней нет трёх дополнительных гейтов.

### Сложности и как они закрыты

- Индексы IMDB в Keras легко перепутать: слово с рангом 1 лежит в последовательности под индексом 4. Свой текст кодируется тем же сдвигом, иначе демо и обучение смотрят в разные векторы.
- Accuracy и precision по-русски оба «точность». В таблицах accuracy названа accuracy, precision оставлена precision, рядом F1, чтобы термины не смешивались.
- Выбор модели по тесту завысил бы качество. Эпоха выбирается по валидации, тест считается один раз на лучших весах.
- Длинный `maxlen` раздувает время, потому что рекуррентный шаг последовательный. Самый долгий прогон в этой работе занял 2.9 мин.
- Паддинг без маски учит сеть на нулях. Включён `mask_zero`, обрезка сохраняет конец отзыва, а не начало.
- На длине 200 провал SimpleRNN может быть умеренным: горизонт ещё не тот, на котором градиент умирает полностью. Поэтому затухание показано и отдельным численным примером, а не только разницей F1.

## 7. Затухание градиента и что с ним делать

Ошибка в SimpleRNN доходит до раннего шага через произведение якобианов. Для `h_t = tanh(W_h h_{t-1} + …)` каждый множитель содержит `tanh'`, а она не больше 1 и на насыщенных участках близка к нулю. После нескольких десятков шагов произведение исчезает, и слово из начала отзыва почти не получает градиент. Взрыв градиента — обратный случай, когда спектральный радиус матрицы больше единицы. Это другая поломка, её не стоит лечить теми же средствами.

Численная иллюстрация без обучения сети, 80 шагов, производные tanh взяты равномерно из диапазона 0.15–0.75 (среднее 0.46). К последнему шагу множитель SimpleRNN равен 5.757e-31. Путь LSTM при forget gate 0.95 равен 1.652e-02. Разница на логарифмической шкале — это и есть причина, по которой ячейка LSTM вообще вводилась.

![Произведение градиента в SimpleRNN и путь через forget gate](outputs/plots/vanishing_gradient.png)


Что имеет смысл делать, от прямого лекарства к обходам.

1. Заменить умножение на почти-тождественный путь. В LSTM ячейка обновляется как `c_t = f_t ⊙ c_{t-1} + i_t ⊙ g_t`. Пока forget gate близка к 1, градиент по `c` идёт назад почти без сжатия. GRU делает то же через update gate, параметров меньше, на коротких отзывах этого обычно хватает. Разрыв виден в разделе 4, с оговоркой из раздела 5: на длинах IMDB простая RNN не обнуляется, но отстаёт.
2. Не обнулять память в начале обучения. Смещение forget gate инициализируют положительным (часто +1), чтобы ячейка сначала помнила, а не стирала. В Keras это `unit_forget_bias=True`, и для LSTM оно включено по умолчанию. Отдельный эксперимент поэтому не ставился: сравнивать пришлось бы с заведомо сломанной настройкой.
3. Держать рекуррентную матрицу близкой к изометрии. Ортогональная инициализация сохраняет норму вектора на линейном шаге, и произведение не схлопывается только из-за случайного спектра. Это не отменяет насыщение tanh, но убирает лишний источник затухания. Glorot для рекуррентной матрицы так не устроен. Сравнение `simple_rnn` и `simple_rnn_glorot` как раз про это; если разрыв маленький, на IMDB его перекрывает разброс обучения и потолок задачи.
4. Обрезать горизонт или дать градиенту короткую дорогу. Truncated BPTT считает градиент только на окне последних шагов: дёшево и честно ограничено. Residual-связь между слоями RNN (не между шагами времени) спасает глубокий стек, но не длинную память. Двунаправленная сеть читает отзыв с конца и с начала, токену у края ближе до выхода, однако зависимость «через весь текст» сама по себе не появляется. В этой работе двунаправленный слой не обучался: на CPU он удваивает уже и так последовательный шаг, а вопрос задания закрывают LSTM и GRU.
5. Не выдавать gradient clipping за лечение затухания. Обрезка нормы градиента (clipnorm в Adam) останавливает взрыв и стабилизирует LSTM, но нулевой градиент из начала последовательности она не увеличивает.
6. Нормализовать масштаб внутри шага. Layer normalization в рекуррентном блоке удерживает активации в чувствительной зоне tanh и этим ослабляет насыщение. Это стабилизация, а не память: длинную зависимость она не создаёт.
7. Убрать необходимость в длинной рекурсии. Attention связывает выход с любым токеном напрямую, путь градиента не растёт с длиной текста. Для тональности IMDB это уже другая модель, не улучшение SimpleRNN. Имеет смысл как следующий шаг, если ошибки из раздела 4 упираются в контраст, размазанный по всему отзыву.
8. Инженерный обход, которым пользуются все туториалы: резать текст. Короткий `maxlen` прячет проблему, потому что произведение якобианов просто не успевает схлопнуться, и одновременно выбрасывает начало отзыва. Кривая F1 от длины в разделе 5 показывает цену этого компромисса отдельно для SimpleRNN и LSTM.

Практический выбор для этой задачи — GRU или LSTM. Ортогональная инициализация остаётся страховкой спектра рекуррентной матрицы, хотя один прогон SimpleRNN с Glorot вышел на одну сотую F1 выше: это шум прогона, не повод выбрасывать изометрию и не доказательство, что она здесь что-то решает. Дальше работают forget-bias LSTM по умолчанию, маска паддинга, обрезка с сохранением конца, dropout на эмбеддинге и перед сигмоидой. SimpleRNN на IMDB не разваливается, но стабильно отстаёт. Клиппинг градиента этот отрыв не закроет.

## Воспроизведение

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python train.py
python serve.py
```

Повторный запуск пропускает уже посчитанные эксперименты в `outputs/experiments`. `python train.py --force` считает всё заново. Интерактивная проверка читает `models/best.keras` и `models/vocab.json`.
