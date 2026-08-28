# **Predicting Instagram Post Virality Using Machine Learning for Content Ranking and Recommendation**

## **Abstract**

Social media platforms such as Instagram process millions of posts and user interactions every day. One of the major challenges in social media content distribution is determining which content has the potential to achieve high levels of engagement and reach. This project proposes a machine learning-based system for predicting whether an Instagram post is likely to become viral based on characteristics available before or during the early stages of content distribution.

The study uses an Instagram analytics dataset containing 29,999 posts and 23 attributes, including account characteristics, follower count, media type, content category, posting time, caption length, hashtag count, call-to-action indicators, engagement metrics, reach, impressions, and a performance bucket label. The target variable classifies posts into four categories: low, medium, high, and viral performance.

The primary objective is to develop a classification model capable of estimating the viral potential of a post while avoiding data leakage from post-publication engagement metrics. Several machine learning algorithms, including Logistic Regression, Decision Tree, Random Forest, and XGBoost, may be evaluated and compared using accuracy, precision, recall, F1-score, and confusion matrices.

The project further proposes a conceptual content-ranking layer in which predicted viral probability can serve as one ranking signal. Rather than attempting to reproduce Instagram's actual recommendation system, the proposed architecture demonstrates how a machine learning model could contribute to a hypothetical feed-ranking system. The study also investigates the limitations of the available dataset, particularly the absence of user-level behavioral signals, watch time, retention, interaction history, and individualized recommendation data.

The expected outcome is a machine learning framework that demonstrates how predictive modeling can be applied to social media content performance while emphasizing responsible model design, prevention of data leakage, and the distinction between content-performance prediction and personalized recommendation.

**Keywords:** Machine Learning, Instagram, Viral Prediction, Classification, Social Media Analytics, Content Recommendation, XGBoost, Random Forest, Feed Ranking

---

# **1\. Introduction**

## **1.1 Background**

Social media platforms have transformed the way people create, consume, and distribute digital content. Instagram, in particular, provides users with multiple mechanisms for discovering content, including the Home Feed, Explore, and Reels. The large volume of content uploaded to the platform creates a ranking problem: the platform must determine which content should be shown to which users and in what order.

A post does not become successful solely because it exists on the platform. Its performance may be affected by characteristics such as the type of media used, the creator's audience size, content category, posting time, caption characteristics, hashtags, and audience interactions.

From a machine learning perspective, this creates an opportunity to study whether historical post data can be used to predict future content performance.

This project focuses specifically on the question:

> **Can machine learning predict whether an Instagram post has a high probability of becoming viral using information available before or during the initial distribution of the post?**

The answer to this question could potentially support a hypothetical content-ranking system. For example, a platform could estimate the expected performance of candidate posts and combine that prediction with other signals when determining content priority.

However, predicting virality and recommending content are two different machine learning problems. A virality model predicts how well a piece of content may perform, whereas a recommendation system determines which content is most relevant to a particular user.

Therefore, this project treats viral prediction as the primary machine learning problem and content ranking as a potential application of the prediction.

---

# **2\. Problem Statement**

Social media platforms must process large quantities of content while attempting to distribute content that is engaging and relevant to users. Manually determining which posts have viral potential is impractical at platform scale.

The problem addressed by this study is the difficulty of estimating the performance potential of an Instagram post before significant engagement has accumulated.

The project investigates whether characteristics such as:

* follower count,  
* account type,  
* media type,  
* content category,  
* posting hour,  
* day of the week,  
* caption length,  
* number of hashtags, and  
* presence of a call-to-action

can be used by machine learning algorithms to predict whether a post will fall into a low, medium, high, or viral performance category.

A secondary problem is determining how such a prediction could be incorporated into a hypothetical content-ranking system without treating predicted virality as the sole criterion for distribution.

---

# **3\. Research Objectives**

## **3.1 General Objective**

To develop and evaluate a machine learning system capable of predicting the viral potential of Instagram posts using historical post and account characteristics.

## **3.2 Specific Objectives**

1. To preprocess and analyze an Instagram post-performance dataset.  
2. To identify characteristics associated with high-performing and viral posts.  
3. To determine which features can be used for prediction without causing data leakage.  
4. To develop classification models for predicting post performance.  
5. To compare Logistic Regression, Decision Tree, Random Forest, and XGBoost models.  
6. To evaluate the models using appropriate classification metrics.  
7. To determine whether pre-publication information is sufficient to accurately predict viral performance using the available dataset.  
8. To analyze the most influential factors contributing to a model's viral prediction.  
9. To design a conceptual ranking mechanism that uses viral probability as one component of content ranking.  
10. To identify limitations of the dataset and explain what additional information would be required for a production-level Instagram recommendation system.

---

# **4\. Research Questions**

The project aims to answer the following questions:

### **RQ1**

Can machine learning predict whether an Instagram post will become viral based on information available before or during its initial distribution?

### **RQ2**

Which post and account characteristics are most strongly associated with viral performance?

### **RQ3**

Which classification algorithm provides the best performance for viral prediction?

### **RQ4**

How does removing post-publication engagement information affect prediction performance?

### **RQ5**

How can viral probability be incorporated into a hypothetical content-ranking system?

### **RQ6**

What additional information would be necessary to develop a realistic personalized Instagram recommendation system?

---

# **5\. Hypothesis**

### **Null Hypothesis (H₀)**

Pre-publication characteristics of an Instagram post do not provide sufficient information for a machine learning model to reliably distinguish between low, medium, high, and viral posts.

### **Alternative Hypothesis (H₁)**

Pre-publication characteristics of an Instagram post provide sufficient information for a machine learning model to reliably distinguish between low, medium, high, and viral posts.

The hypothesis will be evaluated based on model performance against appropriate baselines.

---

# **6\. Scope of the Study**

The project focuses on machine learning prediction of Instagram post performance.

The system will:

* analyze historical Instagram post data;  
* preprocess numerical and categorical features;  
* perform exploratory data analysis;  
* train classification models;  
* predict performance categories;  
* estimate viral probability;  
* evaluate model performance;  
* analyze feature importance;  
* demonstrate a conceptual ranking mechanism.

The project will **not** attempt to reproduce Instagram's actual production recommendation algorithm.

The project also does not attempt to determine whether a post should literally be promoted to users. Instead, it demonstrates how a viral-potential model could serve as one component of a larger recommendation architecture.

---

# **7\. Dataset Description**

The dataset contains:

**29,999 Instagram posts**

and

**23 attributes.**

The dataset covers approximately one year of posts, from November 2024 to November 2025\.

The dataset contains information from several major categories.

## **7.1 Account Information**

| Feature | Description |
| ----- | ----- |
| account\_id | Identifier of the account |
| account\_type | Type of account |
| follower\_count | Number of followers |

## **7.2 Content Information**

| Feature | Description |
| ----- | ----- |
| media\_type | Image, carousel, or reel |
| content\_category | Category of the post |
| caption\_length | Length of caption |
| hashtags\_count | Number of hashtags |
| has\_call\_to\_action | Whether the post contains a CTA |

## **7.3 Timing Information**

| Feature | Description |
| ----- | ----- |
| post\_datetime | Date and time of posting |
| post\_date | Date of posting |
| post\_hour | Hour of posting |
| day\_of\_week | Day of posting |

## **7.4 Performance Information**

| Feature | Description |
| ----- | ----- |
| likes | Number of likes |
| comments | Number of comments |
| shares | Number of shares |
| saves | Number of saves |
| reach | Number of users reached |
| impressions | Number of impressions |
| engagement\_rate | Engagement rate |
| followers\_gained | Followers gained |

## **7.5 Target Variable**

The target variable is:

`performance_bucket_label`

with four classes:

* Low  
* Medium  
* High  
* Viral

The dataset contains approximately equal numbers of examples for each class, which is beneficial for multiclass classification because there is no severe class imbalance.

---

# **8\. Important Data Leakage Consideration**

One of the most important methodological issues in this project is **data leakage**.

Several variables in the dataset represent information that becomes available only after a post has already been published.

For example:

* likes,  
* comments,  
* shares,  
* saves,  
* reach,  
* impressions,  
* engagement rate, and  
* followers gained.

If these variables are used to predict `performance_bucket_label`, the model may obtain information that directly reflects the outcome it is supposed to predict.

For example:

Post  
   ↓  
Receives 100,000 views  
   ↓  
Receives thousands of interactions  
   ↓  
High engagement rate  
   ↓  
Labeled "Viral"

Giving the model those metrics would make the prediction artificially easy.

The model would not really learn:

> "This post is likely to become viral."

Instead, it would learn:

> "This post is viral because it already has viral-level engagement."

This would make the model unsuitable for pre-publication prediction.

Therefore, the primary model should exclude post-publication performance variables.

---

# **9\. Feature Selection**

## **9.1 Primary Predictive Features**

The primary model should use features that are plausibly available before or at the time a post is created.

### **Numerical features**

* follower\_count  
* post\_hour  
* caption\_length  
* hashtags\_count  
* has\_call\_to\_action

### **Categorical features**

* account\_type  
* media\_type  
* content\_category  
* day\_of\_week

These features represent information about the creator, content, and publishing strategy.

---

# **10\. Features Excluded From the Primary Model**

The following variables should be excluded:

* likes  
* comments  
* shares  
* saves  
* reach  
* impressions  
* engagement\_rate  
* followers\_gained

These features are valuable for **analysis**, but not necessarily for predicting viral potential before performance occurs.

They can be used in a secondary experiment to demonstrate the effect of data leakage.

---

# **11\. Proposed Machine Learning Architecture**

The system can be divided into several stages:

Instagram Dataset  
       ↓  
Data Cleaning  
       ↓  
Exploratory Data Analysis  
       ↓  
Feature Selection  
       ↓  
Feature Encoding  
       ↓  
Train/Test Split  
       ↓  
Machine Learning Models  
       ↓  
Performance Evaluation  
       ↓  
Viral Probability  
       ↓  
Content Ranking Layer

The prediction model produces probabilities rather than simply a class.

For example:

Low       \= 0.08  
Medium    \= 0.17  
High      \= 0.30  
Viral     \= 0.45

The system can interpret:

> The model estimates a 45% probability that this post belongs to the viral category.

This probability can then become an input to a ranking system.

---

# **12\. Machine Learning Algorithms**

## **12.1 Logistic Regression**

Logistic Regression will serve as a baseline classification model.

Although the name contains "regression," it is commonly used for classification.

Its purpose in this project is to establish a relatively simple baseline.

Advantages:

* easy to interpret;  
* fast to train;  
* suitable for categorical variables after encoding;  
* useful for establishing baseline performance.

---

# **13\. Decision Tree**

A Decision Tree can learn nonlinear relationships between features.

For example:

Is media\_type \= Reel?  
       |  
      Yes  
       ↓  
Is follower\_count \> X?  
       |  
      Yes  
       ↓  
Is post\_hour between X and Y?  
       |  
      Yes  
       ↓  
Potentially High/Viral

Decision Trees are easy to visualize and explain.

However, they can overfit the training data if the tree becomes too complex.

---

# **14\. Random Forest**

Random Forest combines multiple Decision Trees.

Instead of relying on a single tree:

Tree 1 ─┐  
Tree 2 ─┤  
Tree 3 ─┤  
Tree 4 ─┼──\> Combined Prediction  
Tree 5 ─┤  
...     ┘

The ensemble can capture nonlinear relationships while generally being more robust than an individual decision tree.

Random Forest will be particularly useful for examining feature importance.

---

# **15\. XGBoost**

XGBoost is a gradient-boosting algorithm.

Rather than creating independent trees, it builds trees sequentially.

Conceptually:

First Tree  
    ↓  
Find Errors  
    ↓  
Second Tree focuses on errors  
    ↓  
Find remaining errors  
    ↓  
Third Tree  
    ↓  
...  
    ↓  
Final Prediction

XGBoost is included because social media performance can involve nonlinear relationships and interactions between variables.

For example:

Media Type  
     \+  
Content Category  
     \+  
Posting Time  
     \+  
Follower Count  
     ↓  
Viral Potential

These relationships may not be adequately represented by a simple linear model.

---

# **16\. Model Training Strategy**

A simple random train/test split can be used for an initial experiment.

However, because the dataset contains timestamps, a **time-based split is preferable** for the final experiment.

For example:

November 2024 ───────── September 2025  
             TRAINING

October 2025 ───────── November 2025  
             TESTING

This better represents the real-world scenario:

> Train on historical posts → predict future posts.

A temporal split also reduces the possibility that information from future posts influences the training process.

---

# **17\. Data Preprocessing**

## **17.1 Missing Values**

The dataset description states that some engagement fields may contain missing values.

However, inspection of the provided CSV showed no missing values in the 23 columns.

Therefore, missing-value handling should still be included in the methodology, but the actual dataset currently contains complete records.

If missing values appear during future data collection, numerical variables may be imputed using appropriate methods such as the median, while categorical variables may use the mode or an explicit "Unknown" category.

---

# **18\. Categorical Encoding**

Machine learning algorithms require categorical information to be converted into numerical representations.

For example:

media\_type

image  
carousel  
reel

can be converted through one-hot encoding into:

media\_image  
media\_carousel  
media\_reel

The same process can be applied to:

* account\_type;  
* content\_category;  
* day\_of\_week.

---

# **19\. Numerical Scaling**

Scaling is especially useful for algorithms such as Logistic Regression.

Numerical features include:

* follower\_count;  
* post\_hour;  
* caption\_length;  
* hashtags\_count.

Standardization can transform features into comparable scales.

Tree-based models such as Random Forest and XGBoost generally do not require scaling, but applying consistent preprocessing makes model comparison easier.

---

# **20\. Exploratory Data Analysis**

EDA will investigate relationships between content characteristics and performance.

Important analyses include:

### **Media Type vs Performance**

Determine whether:

* image;  
* carousel;  
* reel

have different proportions of viral posts.

### **Posting Time vs Performance**

Analyze:

* hour of day;  
* day of week.

### **Follower Count vs Performance**

Investigate whether larger accounts are more likely to produce viral posts.

### **Content Category vs Performance**

Compare categories such as:

* Technology;  
* Fitness;  
* Comedy;  
* Food;  
* Travel;  
* Fashion;  
* Music;  
* Beauty;  
* Photography;  
* Lifestyle.

### **Caption Length vs Performance**

Determine whether caption length is associated with performance.

### **Hashtag Count vs Performance**

Investigate whether hashtag quantity is associated with viral performance.

---

# **21\. Baseline Analysis**

A four-class classification problem has an approximate random baseline of:

1 / 4 \= 25%

Because the provided dataset has almost perfectly balanced classes, a model achieving approximately 25% accuracy would not demonstrate meaningful predictive capability.

A useful model should therefore perform substantially better than the baseline.

However, initial testing using only pre-publication features produced approximately 25% accuracy for both Logistic Regression and Random Forest.

This is an important preliminary finding.

It suggests that the current dataset's pre-publication variables may contain **limited information about the target label**.

This should not be hidden from the research.

Instead, it becomes an important result:

> The available account, content, and timing features alone may not be sufficient to predict viral performance accurately.

---

# **22\. Why the Initial Result Matters**

The project should not be designed around the assumption that the model must achieve high accuracy.

Machine learning research should answer whether the available information actually contains predictive signal.

If:

Random baseline ≈ 25%

Model ≈ 25%

then the correct conclusion is not:

> "The model failed."

A more scientifically appropriate conclusion is:

> "The available pre-publication features did not provide sufficient predictive information for reliable four-class viral-performance classification."

This leads to an important investigation:

**What information is missing?**

---

# **23\. Potential Missing Predictive Signals**

A real Instagram recommendation or virality system would likely have access to far more information than this dataset.

Potentially important variables include:

### **Early engagement**

* likes during first 5 minutes;  
* comments during first 10 minutes;  
* shares during first hour;  
* saves during first hour.

### **Video behavior**

For Reels:

* average watch time;  
* completion rate;  
* replay rate;  
* skip rate;  
* watch-through percentage.

### **Audience behavior**

* previous interactions with the creator;  
* similar content previously watched;  
* user interest categories;  
* accounts followed;  
* previous likes;  
* previous shares;  
* previous saves.

### **Content similarity**

* similarity between the post and previously successful posts;  
* image embeddings;  
* video embeddings;  
* caption semantics;  
* audio/music information.

### **Distribution signals**

* initial impressions;  
* recommendation impressions;  
* Explore impressions;  
* Reels impressions;  
* follower vs non-follower reach.

These are not available in the current dataset.

---

# **24\. Virality Prediction vs Recommendation**

This distinction is fundamental.

### **Virality Prediction**

The model asks:

> "How likely is this post to perform extremely well?"

Example:

Post A → 82% viral probability  
Post B → 34% viral probability

### **Recommendation**

A recommendation system asks:

> "Which post should this particular user see?"

For example:

User A

Post A → highly relevant  
Post B → moderately relevant  
Post C → irrelevant

A post can be highly viral but still be inappropriate for a particular user.

Therefore:

**Virality ≠ Relevance**

A realistic recommendation system must optimize both.

---

# **25\. Proposed Ranking System**

The proposed system should therefore have two conceptual components.

## **Component 1: Viral Prediction**

Post Features  
     ↓  
ML Model  
     ↓  
P(Viral)

Example:

P(Viral) \= 0.72

## **Component 2: User Relevance**

A separate recommendation component would estimate:

P(User engages | Post)

The two signals could then be combined:

Final Ranking Score \=  
      Viral Potential  
      \+  
      User Relevance  
      \+  
      Freshness  
      \+  
      Quality/Safety

For example:

Ranking Score \=  
0.30 × Viral Potential  
\+  
0.50 × User Relevance  
\+  
0.20 × Freshness

These weights are illustrative and **not representative of Meta's actual ranking system**.

---

# **26\. Proposed Feed-Ranking Example**

Suppose three posts are available.

| Post | Viral Probability | User Relevance | Freshness | Final Score |
| ----- | ----- | ----- | ----- | ----- |
| A | 0.90 | 0.40 | 0.80 | 0.62 |
| B | 0.65 | 0.95 | 0.90 | 0.81 |
| C | 0.85 | 0.70 | 0.50 | 0.72 |

The system would rank:

1\. Post B  
2\. Post C  
3\. Post A

Even though Post A has the highest viral probability, Post B ranks higher because it is more relevant to the individual user.

This illustrates why **a viral prediction model should be treated as a ranking signal rather than the entire recommendation algorithm.**

---

# **27\. Proposed System Architecture**

                   INSTAGRAM POSTS  
                           |  
                           ↓  
                  DATA COLLECTION  
                           |  
                           ↓  
                    DATA CLEANING  
                           |  
                           ↓  
                  FEATURE ENGINEERING  
                           |  
              ┌────────────┴────────────┐  
              ↓                         ↓  
       Content Features           Account Features  
              |                         |  
              └────────────┬────────────┘  
                           ↓  
                    ML CLASSIFIER  
                           |  
             ┌─────────────┼─────────────┐  
             ↓             ↓             ↓  
          Low           High           Viral  
                           |  
                           ↓  
                  Viral Probability  
                           |  
                           ↓  
              CONTENT RANKING LAYER  
                           |  
              ┌────────────┴────────────┐  
              ↓                         ↓  
       Viral Potential            User Relevance  
              |                         |  
              └────────────┬────────────┘  
                           ↓  
                    RANKING SCORE  
                           |  
                           ↓  
                    FEED / REELS

---

# **28\. Model Evaluation**

The models should be evaluated using multiple metrics.

## **Accuracy**

Accuracy measures the percentage of predictions that are correct.

Accuracy \=  
Correct Predictions / Total Predictions

Because the classes are balanced, accuracy is useful, but it should not be the only metric.

---

# **29\. Precision**

Precision answers:

> "When the model predicts viral, how often is the post actually viral?"

This is particularly important because falsely identifying posts as viral could cause the ranking system to over-promote low-quality content.

---

# **30\. Recall**

Recall answers:

> "Of all truly viral posts, how many did the model successfully identify?"

High recall is useful when the objective is to discover as many potentially viral posts as possible.

---

# **31\. F1-Score**

F1-score combines precision and recall.

It is useful when both false positives and false negatives matter.

For this multiclass problem, **macro F1-score** should be reported because it gives equal importance to each class.

---

# **32\. Confusion Matrix**

A confusion matrix will show where the model makes mistakes.

Example:

                Predicted  
              L    M    H    V

Actual L      ✓  
Actual M           ✓  
Actual H                ✓  
Actual V                     ✓

A particularly important error is:

Actual Viral → Predicted Low

because the system failed to identify potentially high-performing content.

Another important error is:

Actual Low → Predicted Viral

because the system incorrectly considers low-performing content to be viral.

---

# **33\. Feature Importance**

For tree-based models, feature importance can be analyzed.

Potentially important variables may include:

* follower\_count;  
* media\_type;  
* post\_hour;  
* content\_category;  
* hashtags\_count;  
* caption\_length.

However, feature importance must be interpreted carefully.

Feature importance does not automatically mean:

> "Changing this feature will cause virality."

It only indicates that the feature contributes to the model's predictions.

---

# **34\. Explainable AI**

To make the project more understandable, SHAP or similar explainability techniques can be considered for XGBoost.

For example, the system could explain:

Prediction: Viral

Factors increasing prediction:  
\+ Reel  
\+ High follower count  
\+ Certain content category

Factors decreasing prediction:  
\- Low historical account size  
\- Unfavorable posting time

This makes the model easier to analyze and present.

---

# **35\. Experimental Design**

The study should conduct multiple experiments.

## **Experiment 1: Baseline**

Train:

* Logistic Regression.

Purpose:

Establish a baseline.

## **Experiment 2: Tree-Based Model**

Train:

* Decision Tree.

Purpose:

Determine whether nonlinear decision boundaries improve performance.

## **Experiment 3: Ensemble Model**

Train:

* Random Forest.

Purpose:

Determine whether combining multiple trees improves predictive performance.

## **Experiment 4: Gradient Boosting**

Train:

* XGBoost.

Purpose:

Determine whether gradient boosting produces better predictive performance.

## **Experiment 5: Leakage Experiment**

Train a separate model using post-publication engagement metrics.

Purpose:

Demonstrate how leakage artificially increases predictive performance.

The results should explicitly explain why such a model would not be appropriate for pre-publication prediction.

---

# **36\. Expected Results**

The expected result is not necessarily that one model will achieve extremely high accuracy.

Instead, the study expects to determine:

1. whether the available features contain meaningful predictive information;  
2. which algorithm performs best;  
3. which features contribute most to predictions;  
4. whether pre-publication prediction is feasible;  
5. how much performance improves when post-publication information is introduced;  
6. why a production-level system would require additional signals.

The preliminary experiment suggests that pre-publication features may provide limited predictive power in the current dataset.

This should be verified through the complete experimental pipeline.

---

# **37\. Possible Findings**

### **Scenario A: Strong Performance**

If XGBoost substantially exceeds the 25% baseline:

Baseline \= 25%  
XGBoost \= 65%

then the study can conclude that the available features contain useful predictive information.

### **Scenario B: Moderate Performance**

If:

Baseline \= 25%  
XGBoost \= 40%

then the model provides some predictive signal but is not sufficiently reliable for independent ranking.

### **Scenario C: Near-Random Performance**

If:

Baseline \= 25%  
XGBoost ≈ 25%

then the available features are insufficient for reliable prediction.

This would strongly motivate collecting additional behavioral and early-engagement features.

---

# **38\. Limitations**

## **38.1 Limited User-Level Information**

The dataset does not contain individual user behavior.

A real recommendation system requires information about:

* what users watch;  
* what users like;  
* what users skip;  
* what users share;  
* what users save;  
* which creators users interact with.

Therefore, the proposed system cannot perform personalized recommendations.

---

## **38.2 No Watch-Time Information**

Watch time is particularly important for video-based content.

The dataset does not provide:

* video duration;  
* watch time;  
* completion rate;  
* replay rate;  
* skip behavior.

Therefore, the model cannot determine whether users actually watched a Reel.

---

## **38.3 Limited Content Understanding**

The dataset contains metadata such as:

content\_category \= Fitness  
media\_type \= Reel

but it does not contain the actual image, video, audio, or caption semantics.

Consequently, the model cannot understand whether the content itself is funny, visually appealing, informative, controversial, or emotionally engaging.

---

## **38.4 Synthetic/Predefined Target Concerns**

The target label `performance_bucket_label` should be investigated carefully.

If the label was generated from existing engagement metrics, then it represents an operational performance classification rather than an independently observed definition of virality.

This means:

> The model is predicting the dataset's definition of "viral," not necessarily the real-world phenomenon of virality.

The methodology should document how the label was originally created if that information is available.

---

## **38.5 Time Period**

The dataset covers approximately one year.

Social media behavior changes rapidly, so relationships discovered in one period may not remain valid indefinitely.

---

# **39\. Ethical Considerations**

A system designed to optimize content distribution could create unintended consequences.

Optimizing solely for engagement may encourage:

* sensational content;  
* misleading information;  
* emotionally manipulative content;  
* repetitive content;  
* spam;  
* clickbait.

Therefore, a production-level recommendation system should not optimize solely for viral probability.

Additional constraints should consider:

* content safety;  
* user well-being;  
* authenticity;  
* diversity;  
* relevance;  
* misinformation;  
* spam detection;  
* creator fairness.

The proposed project therefore treats viral probability as **one signal among several**, rather than as the ultimate objective.

---

# **40\. Recommended Ranking Objective**

Instead of:

MAXIMIZE VIRALITY

a better conceptual objective is:

MAXIMIZE USER VALUE

where viral potential is only one factor.

A conceptual ranking function could be:

Score \=  
w₁(User Relevance)  
\+  
w₂(Viral Potential)  
\+  
w₃(Freshness)  
\+  
w₄(Content Quality)  
\+  
w₅(Diversity)

where:

w₁ \+ w₂ \+ w₃ \+ w₄ \+ w₅ \= 1

The weights should be learned or tuned experimentally rather than arbitrarily selected in a real system.

---

# **41\. Proposed Application**

The final application could be presented as a hypothetical **Instagram Content Intelligence and Ranking System**.

A creator or content system provides:

Media Type: Reel  
Category: Technology  
Followers: 30,000  
Posting Hour: 19  
Day: Friday  
Caption Length: 150  
Hashtags: 6  
CTA: Yes

The model outputs:

Low:      8%  
Medium:  17%  
High:    25%  
Viral:   50%

The application can then report:

Viral Probability: 50%

Prediction: Potentially Viral

For a hypothetical platform ranking system, this score could then be combined with user relevance and other ranking signals.

---

# **42\. Future Improvements**

The project can be expanded significantly.

## **42.1 Early-Engagement Prediction**

Instead of predicting virality before publication, the system could make predictions after the first few minutes.

Example:

Post Published  
      ↓  
First 5 minutes  
      ↓  
Likes  
Comments  
Shares  
Saves  
Watch Time  
      ↓  
ML Model  
      ↓  
Viral Probability

This would likely be much more realistic.

---

## **42.2 Personalized Recommendation**

Add user-level data:

User  
 ├── interests  
 ├── watch history  
 ├── likes  
 ├── shares  
 ├── saves  
 └── follows

Then build a recommendation model that predicts:

P(User engages with Post)

---

## **42.3 Natural Language Processing**

Caption text could be analyzed using NLP.

Potential features:

* sentiment;  
* topic;  
* keywords;  
* emotional intensity;  
* semantic similarity.

---

## **42.4 Computer Vision**

For images and videos, computer vision could extract:

* objects;  
* scenes;  
* facial expressions;  
* visual style;  
* image embeddings.

This would make the system multimodal.

---

## **42.5 Time-Series Modeling**

Post performance can be treated as a time-dependent process.

For example:

0 min → 10 engagements  
5 min → 25 engagements  
10 min → 60 engagements  
30 min → 180 engagements  
1 hr → 500 engagements

The growth trajectory itself could become a predictor.

---

# **43\. Proposed Development Methodology**

The project can follow the following workflow:

1\. Dataset Collection  
        ↓  
2\. Data Understanding  
        ↓  
3\. Data Cleaning  
        ↓  
4\. Exploratory Data Analysis  
        ↓  
5\. Leakage Detection  
        ↓  
6\. Feature Engineering  
        ↓  
7\. Train/Test Split  
        ↓  
8\. Model Training  
        ↓  
9\. Hyperparameter Tuning  
        ↓  
10\. Model Evaluation  
        ↓  
11\. Feature Importance  
        ↓  
12\. Viral Prediction  
        ↓  
13\. Ranking Simulation  
        ↓  
14\. Analysis and Conclusions

---

# **44\. Technology Stack**

The project can be implemented using free and open-source tools.

### **Programming Language**

**Python**

### **Data Processing**

* pandas  
* NumPy

### **Visualization**

* Matplotlib  
* Seaborn

### **Machine Learning**

* Scikit-learn  
* XGBoost

### **Development Environment**

* Jupyter Notebook  
* Google Colab  
* VS Code

### **Optional Explainability**

* SHAP

No deep learning framework is required for the core project.

---

# **45\. Evaluation Table**

The final paper should contain a table similar to:

| Model | Accuracy | Precision | Recall | Macro F1 |
| ----- | ----- | ----- | ----- | ----- |
| Random Baseline | 25.0% | — | — | — |
| Logistic Regression | TBD | TBD | TBD | TBD |
| Decision Tree | TBD | TBD | TBD | TBD |
| Random Forest | TBD | TBD | TBD | TBD |
| XGBoost | TBD | TBD | TBD | TBD |

The actual values should be filled in after the final experimental pipeline is completed.

---

# **46\. Conclusion**

This project proposes a machine learning framework for predicting Instagram post virality and investigating how such predictions could contribute to content-ranking systems.

The core problem is formulated as a multiclass classification task in which posts are categorized as low, medium, high, or viral. Multiple machine learning algorithms can be evaluated, including Logistic Regression, Decision Tree, Random Forest, and XGBoost.

A major methodological consideration is preventing data leakage. Post-publication engagement metrics such as likes, comments, shares, reach, impressions, and engagement rate should not be used as predictors when the objective is to predict whether a post will become viral before its performance occurs.

Preliminary analysis of the provided dataset indicates that the target classes are nearly perfectly balanced. More importantly, an initial experiment using only pre-publication characteristics achieved approximately 25% accuracy, which is close to the random baseline for a four-class problem. This suggests that the current dataset may not contain enough predictive information to reliably identify viral posts before significant engagement occurs.

Rather than considering this a failure, the finding demonstrates an important limitation of the available data. Viral performance may depend on information not represented in the dataset, including early engagement velocity, watch time, retention, user-level behavior, content semantics, and personalized relevance.

The project therefore distinguishes between **viral prediction** and **recommendation**. A viral prediction model can estimate the probability that content will perform strongly, but a real feed-ranking system must also determine whether that content is relevant and valuable to an individual user.

Consequently, the proposed architecture treats viral probability as one ranking signal among several. A future production-level system could combine viral potential with personalized relevance, freshness, content quality, safety, and diversity.

The project ultimately demonstrates an important principle in machine learning:

> **A highly accurate prediction model is only useful when its inputs are available at the time the prediction is supposed to be made and when the prediction represents the real-world problem being solved.**

---

# **47\. Proposed Final Project Title**

### **Primary Title**

**Predicting Instagram Post Virality Using Machine Learning for Content Ranking and Recommendation**

### **Alternative More Technical Title**

**Machine Learning-Based Prediction of Instagram Post Viral Potential Using Content, Account, and Temporal Features**

### **Alternative Research-Oriented Title**

**An Evaluation of Machine Learning Approaches for Predicting Instagram Post Virality**

---

# **48\. Final Recommended Project Direction**

The strongest version of this project is **not** simply:

Dataset  
   ↓  
XGBoost  
   ↓  
Viral / Not Viral

Instead, build it as:

               HISTORICAL POSTS  
                       ↓  
                 DATA ANALYSIS  
                       ↓  
              LEAKAGE PREVENTION  
                       ↓  
           PRE-PUBLICATION FEATURES  
                       ↓  
       ┌───────────────┼────────────────┐  
       ↓               ↓                ↓  
  Logistic         Random Forest     XGBoost  
 Regression  
       └───────────────┼────────────────┘  
                       ↓  
                 MODEL COMPARISON  
                       ↓  
               VIRAL PROBABILITY  
                       ↓  
            ┌─────────────────────┐  
            │  RANKING SIMULATION │  
            └──────────┬──────────┘  
                       ↓  
       Viral Potential \+ User Relevance  
                       ↓  
               FINAL RANKING

This gives the project **two layers**:

**Layer 1 — Machine Learning:**  
Predict whether a post has viral potential.

**Layer 2 — Recommendation System:**  
Demonstrate how that prediction could theoretically contribute to ranking content.

That distinction will make your project much more technically defensible than claiming that an XGBoost model alone can determine what Instagram should put on someone's feed.

