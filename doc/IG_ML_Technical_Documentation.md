# **Instagram Viral Post Prediction and Content Ranking System**

## **Technical Development Documentation**

---

# **1\. Project Overview**

## **1.1 Project Title**

**Instagram Viral Post Prediction and Content Ranking System Using Machine Learning**

Alternative academic title:

**Machine Learning-Based Prediction of Instagram Post Virality Using Account, Content, and Temporal Features**

---

# **2\. Executive Technical Summary**

This project develops a machine learning system that predicts whether an Instagram post has the potential to become viral.

The primary machine learning problem is formulated as a **multiclass classification problem**.

The system receives information about a post such as:

* account type;  
* follower count;  
* media type;  
* content category;  
* traffic source;  
* posting time;  
* day of the week;  
* caption length;  
* hashtag count;  
* call-to-action indicator.

The model then predicts the post's expected performance category:

Low  
Medium  
High  
Viral

The most important design principle is that the model should only use information that would realistically be available at the moment the prediction is made.

Post-publication metrics such as:

* likes;  
* comments;  
* shares;  
* saves;  
* reach;  
* impressions;  
* engagement rate;  
* followers gained

should not be used in the primary **pre-publication** model because they may contain information about the outcome itself.

The project consists of two major technical layers:

LAYER 1: VIRAL PREDICTION

Post Features  
      ↓  
Machine Learning Model  
      ↓  
Performance Probabilities  
      ↓  
P(Viral)

and:

LAYER 2: CONTENT RANKING

Viral Probability  
       \+  
User Relevance  
       \+  
Freshness  
       \+  
Other Ranking Signals  
       ↓  
Ranking Score  
       ↓  
Ranked Feed

The first layer is the actual machine learning component developed using the dataset.

The second layer is a conceptual ranking simulation showing how viral probability could become one signal in a larger social-media recommendation system.

The project does **not** claim to reproduce Instagram's actual ranking algorithm.

---

# **3\. Problem Definition**

## **3.1 Real-World Problem**

Social media platforms receive enormous quantities of content.

If every post were shown equally to every user, users would be exposed to an overwhelming amount of content.

A platform therefore needs mechanisms for determining:

1. which posts have potential;  
2. which posts are relevant to a particular user;  
3. which posts should receive additional distribution;  
4. how posts should be ordered in a feed.

One component of this problem is estimating content performance.

The project therefore investigates:

> **Can machine learning predict whether an Instagram post is likely to become viral using information available before significant post performance occurs?**

---

# **4\. Project Objectives**

## **4.1 General Objective**

To develop and evaluate a machine learning system capable of predicting the viral performance potential of Instagram posts.

## **4.2 Specific Objectives**

The project aims to:

1. Understand the structure and characteristics of an Instagram analytics dataset.  
2. Identify relationships between post characteristics and performance.  
3. Define an appropriate operational meaning of "viral."  
4. Identify potential data leakage within the dataset.  
5. Select features that are realistically available at prediction time.  
6. Perform feature engineering and preprocessing.  
7. Develop multiple classification models.  
8. Compare Logistic Regression, Decision Tree, Random Forest, and XGBoost.  
9. Evaluate model performance using appropriate classification metrics.  
10. Analyze which features contribute most strongly to viral predictions.  
11. Generate probability estimates for viral performance.  
12. Simulate how viral probability could contribute to content ranking.  
13. Analyze the limitations of using the current dataset for real-world recommendation.  
14. Propose improvements required for a more realistic social-media ranking system.

---

# **5\. Research Questions**

The project should answer the following questions.

### **RQ1**

Can machine learning predict whether an Instagram post will become viral using pre-publication information?

### **RQ2**

Which account, content, and temporal features are most associated with viral performance?

### **RQ3**

Which machine learning algorithm performs best for predicting Instagram post performance?

### **RQ4**

How does post-publication information affect prediction performance?

### **RQ5**

How can predicted viral probability be incorporated into a conceptual content-ranking system?

### **RQ6**

What additional data would be required to develop a realistic personalized Instagram recommendation system?

---

# **6\. Dataset**

## **6.1 Dataset Description**

The project uses an Instagram analytics dataset containing:

Rows:    29,999  
Columns: 23

The dataset covers approximately one year:

November 2024 – November 2025

It contains information relating to:

* Instagram accounts;  
* post content;  
* posting time;  
* engagement;  
* exposure;  
* traffic sources;  
* performance classification.

---

# **7\. Dataset Feature Categories**

The first task is to categorize all 23 columns.

Create a feature documentation table.

## **7.1 Account Features**

Potential account-related variables include:

account\_id  
account\_type  
follower\_count

These describe the creator or account associated with the post.

---

## **7.2 Content Features**

Potential content-related variables include:

media\_type  
content\_category  
caption\_length  
hashtags\_count  
has\_call\_to\_action

These describe the characteristics of the post itself.

---

## **7.3 Temporal Features**

Potential timing variables include:

post\_datetime  
post\_date  
post\_hour  
day\_of\_week

These describe when the post was published.

---

## **7.4 Distribution and Engagement Features**

These include:

likes  
comments  
shares  
saves  
reach  
impressions  
engagement\_rate  
followers\_gained

These represent what happened after the content was distributed.

---

## **7.5 Target**

The primary target is:

performance\_bucket\_label

with four classes:

Low  
Medium  
High  
Viral

---

# **8\. The Most Important Design Decision: Prediction Time**

Before developing the model, define exactly when the prediction happens.

This is called the **prediction point** or **prediction time**.

There are three possible versions.

---

## **8.1 Pre-Publication Prediction**

The model makes a prediction before the post is published.

Create Post  
     ↓  
ML Prediction  
     ↓  
Publish

Available information could include:

Account  
Content  
Caption  
Hashtags  
Posting Time

This is the primary version recommended for this project.

---

## **8.2 Early-Distribution Prediction**

The model waits for a short period after publication.

Publish  
   ↓  
First 5–30 minutes  
   ↓  
Collect early signals  
   ↓  
Predict viral potential

Potential inputs include:

early likes  
early comments  
early shares  
early saves  
early reach  
watch time

This is arguably more realistic for a platform-level distribution system.

However, the current dataset may not contain these time-windowed signals.

This should therefore be treated as an advanced extension.

---

## **8.3 Post-Performance Classification**

The model receives complete performance information and predicts the performance category.

Post  
 ↓  
Complete Engagement  
 ↓  
Performance Classification

This can be useful for analysis, but it should not be presented as genuine pre-publication viral prediction.

---

# **9\. Recommended Prediction Point**

Use:

> **Pre-publication prediction**

for the primary experiment.

This gives the project a clear question:

> Can we estimate viral potential before the post has accumulated significant engagement?

---

# **10\. Defining Virality**

The dataset already contains:

performance\_bucket\_label

with a:

Viral

category.

However, investigate how this label was originally generated.

This is extremely important.

For example, if the dataset creator generated the label using:

engagement\_rate  
        ↓  
threshold  
        ↓  
performance bucket

then the target is derived from post-performance metrics.

The model would therefore be predicting the dataset's definition of viral performance rather than independently discovering the concept of virality.

Document this clearly.

---

# **11\. Operational Definition**

For this project:

> **A viral post is defined as a post belonging to the dataset's "Viral" performance category.**

This definition is appropriate because it gives the model a concrete classification target.

However, the paper should state that this definition is dataset-specific.

---

# **12\. Data Leakage**

Data leakage is one of the most important technical concerns in this project.

Data leakage occurs when information that would not be available when making the prediction is provided to the model.

Consider:

Post Published  
      ↓  
100,000 impressions  
      ↓  
10,000 likes  
      ↓  
2,000 shares  
      ↓  
Viral

If the model receives:

likes  
shares  
impressions

it already receives information strongly related to the outcome.

The model can therefore "cheat."

---

# **13\. Primary Feature Policy**

Divide the dataset into two groups.

## **Group A: Prediction Features**

Information available before publication.

Examples:

account\_type  
follower\_count  
media\_type  
content\_category  
post\_hour  
day\_of\_week  
caption\_length  
hashtags\_count  
has\_call\_to\_action

## **Group B: Outcome/Performance Features**

Information generated after publication.

Examples:

likes  
comments  
shares  
saves  
reach  
impressions  
engagement\_rate  
followers\_gained

Group B should be excluded from the primary pre-publication model.

---

# **14\. Leakage Experiment**

A useful research experiment is to deliberately create two models.

### **Model A**

Uses:

Pre-publication features

### **Model B**

Uses:

Pre-publication features  
\+  
Post-publication metrics

Compare them.

If Model B performs dramatically better, explain why.

The conclusion should be:

> The performance improvement is likely caused by access to information that is directly associated with the target, demonstrating the effect of data leakage.

This makes the project stronger because you demonstrate that you understand the problem rather than simply excluding features without justification.

---

# **15\. Data Understanding Phase**

Before modeling, inspect the dataset.

The first technical tasks are:

Load dataset  
       ↓  
Inspect dimensions  
       ↓  
Inspect columns  
       ↓  
Inspect data types  
       ↓  
Inspect missing values  
       ↓  
Inspect duplicates  
       ↓  
Inspect unique categories  
       ↓  
Inspect target distribution

---

# **16\. Data Quality Checks**

Perform the following checks.

## **16.1 Missing Values**

Determine:

Which columns contain NaN?  
How many?  
What percentage?

The dataset description states that some engagement fields may contain missing values.

Verify this instead of assuming it.

---

## **16.2 Duplicate Rows**

Determine whether identical records exist.

If duplicates are found, investigate whether they represent:

* genuine duplicate records;  
* repeated posts;  
* data-export artifacts.

Don't automatically delete them without understanding why they exist.

---

## **16.3 Invalid Values**

Look for:

negative followers  
negative likes  
invalid hours  
invalid dates  
impossible percentages

---

# **17\. Target Distribution**

Calculate:

count(Low)  
count(Medium)  
count(High)  
count(Viral)

The provided dataset is approximately balanced:

Low      ≈ 7,500  
Medium   ≈ 7,499  
High     ≈ 7,500  
Viral    ≈ 7,500

Therefore, severe class imbalance is not expected.

Still verify the distribution yourself.

---

# **18\. Exploratory Data Analysis**

EDA should investigate the relationships between features and the target.

The purpose isn't simply to make attractive charts.

The purpose is to answer:

> What characteristics appear to distinguish viral posts?

---

# **19\. Media Type Analysis**

Analyze:

media\_type  
       ↓  
performance\_bucket

Questions:

* Are Reels more frequently viral?  
* Are carousels different from images?  
* Is one media type disproportionately represented in high-performance posts?

Do not interpret association as causation.

---

# **20\. Follower Count Analysis**

Analyze:

follower\_count  
       ↓  
performance\_bucket

Questions:

* Are larger accounts more likely to produce viral posts?  
* Is follower count strongly skewed?  
* Does performance differ between small and large accounts?

Because follower counts can be heavily skewed, investigate the distribution before modeling.

---

# **21\. Posting Time Analysis**

Analyze:

post\_hour  
day\_of\_week

against:

performance\_bucket

Questions:

* Are some hours associated with higher performance?  
* Are weekends different?  
* Does performance vary by day?

This analysis can later support the content-ranking component.

---

# **22\. Content Category Analysis**

Analyze:

content\_category  
       ↓  
performance\_bucket

Determine whether particular categories appear more often in the viral class.

---

# **23\. Caption Analysis**

Investigate:

caption\_length  
       ↓  
performance

Determine whether caption length appears associated with performance.

If the actual caption text is not available, do not claim that the model understands caption meaning.

It only understands caption-related numerical characteristics.

---

# **24\. Hashtag Analysis**

Analyze:

hashtags\_count  
       ↓  
performance

Determine whether hashtag quantity is associated with performance.

Again, do not conclude that hashtags cause virality.

---

# **25\. Feature Selection**

After EDA, create your modeling feature set.

For the primary model:

X \=  
account\_type  
follower\_count  
media\_type  
content\_category  
post\_hour  
day\_of\_week  
caption\_length  
hashtags\_count  
has\_call\_to\_action

Target:

y \=  
performance\_bucket\_label

Remove identifiers unless there is a legitimate predictive reason to retain them.

For example:

account\_id  
post\_id

are normally identifiers rather than useful predictive variables.

---

# **26\. Feature Engineering**

Feature engineering transforms raw variables into representations that ML algorithms can use effectively.

Potential operations include:

### **Time features**

From datetime:

hour  
day  
day\_of\_week  
month  
weekend

Be careful about redundant variables.

---

## **26.1 Follower Count Transformation**

Inspect the distribution of follower count.

If heavily skewed, consider a logarithmic transformation.

The reason is that follower counts often span large orders of magnitude.

For example:

1,000  
10,000  
100,000  
1,000,000

A raw linear scale may not represent the relationship effectively.

---

# **27\. Categorical Encoding**

Your dataset contains categorical features.

Examples:

account\_type  
media\_type  
content\_category  
traffic\_source  
day\_of\_week

Most traditional ML models require numerical input.

Use appropriate categorical encoding.

For nominal variables, one-hot encoding is a straightforward choice.

Do not arbitrarily assign:

Image \= 1  
Reel \= 2  
Carousel \= 3

because that creates an artificial numerical ordering.

---

# **28\. Numerical Scaling**

Scaling is useful for models such as Logistic Regression.

Typical numerical features include:

follower\_count  
post\_hour  
caption\_length  
hashtags\_count

Tree-based algorithms such as Random Forest and XGBoost generally do not require feature scaling.

The preprocessing strategy can therefore differ depending on the model.

---

# **29\. Preprocessing Pipeline**

The recommended architecture is:

Raw Dataset  
     ↓  
Train/Test Split  
     ↓  
Fit Preprocessor on Training Data  
     ↓  
Transform Training Data  
     ↓  
Transform Validation/Test Data

Do not fit preprocessing on the entire dataset before splitting.

Otherwise, information from the test set can indirectly influence training.

Investigate:

ColumnTransformer  
Pipeline  
OneHotEncoder  
StandardScaler

in scikit-learn.

The goal is reproducibility.

---

# **30\. Train/Validation/Test Strategy**

Use three conceptual datasets:

Training  
Validation  
Testing

### **Training**

Used to learn model parameters.

### **Validation**

Used to compare configurations and tune hyperparameters.

### **Testing**

Used only for final evaluation.

---

# **31\. Temporal Split**

Because the dataset contains dates, a time-based split is strongly recommended for the final experiment.

For example:

Earlier posts  
      ↓  
Training

Later posts  
      ↓  
Testing

This simulates the real-world situation:

> Train on historical posts → predict future posts.

This is preferable to blindly shuffling all posts together.

---

# **32\. Baseline Model**

Before sophisticated algorithms, establish a baseline.

Because the four target classes are approximately balanced:

Low  
Medium  
High  
Viral

a random classifier has an approximate accuracy baseline of:

25%

Your ML models should be compared against this.

A majority-class classifier should also be evaluated.

---

# **33\. Logistic Regression**

The first ML model should be Logistic Regression.

Purpose:

* establish a simple baseline;  
* provide an interpretable model;  
* determine whether relationships are sufficiently simple to classify the classes.

Input:

preprocessed features

Output:

Low  
Medium  
High  
Viral

and ideally:

P(Low)  
P(Medium)  
P(High)  
P(Viral)

The probabilities will later be useful for ranking.

---

# **34\. Decision Tree**

The second model should be a Decision Tree.

Conceptually:

Is media\_type Reel?  
        |  
       Yes  
        ↓  
Is follower\_count high?  
        |  
       Yes  
        ↓  
Is posting time favorable?  
        |  
       Yes  
        ↓  
High/Viral

The purpose is to test whether nonlinear relationships improve classification.

Important parameters to investigate include:

max\_depth  
min\_samples\_split  
min\_samples\_leaf  
criterion

---

# **35\. Random Forest**

The third model should be Random Forest.

Conceptually:

            Dataset  
                ↓  
       ┌────────┼────────┐  
       ↓        ↓        ↓  
     Tree 1   Tree 2   Tree 3  
       ↓        ↓        ↓  
       └────────┼────────┘  
                ↓  
         Final Prediction

Random Forest can model nonlinear relationships while reducing some of the instability of a single Decision Tree.

Investigate:

n\_estimators  
max\_depth  
min\_samples\_split  
min\_samples\_leaf  
max\_features

---

# **36\. XGBoost**

XGBoost should be your primary advanced traditional ML model.

It belongs to the gradient boosting family.

Its conceptual process is:

Initial prediction  
       ↓  
Find errors  
       ↓  
Build tree targeting errors  
       ↓  
Update prediction  
       ↓  
Find remaining errors  
       ↓  
Build another tree  
       ↓  
...  
       ↓  
Final prediction

Investigate:

n\_estimators  
learning\_rate  
max\_depth  
subsample  
colsample\_bytree  
min\_child\_weight  
reg\_alpha  
reg\_lambda

Do not tune everything simultaneously at the beginning.

Start with a reasonable baseline, then tune systematically.

---

# **37\. Model Comparison**

The models should be compared using a common evaluation framework.

Recommended models:

Random Baseline  
Logistic Regression  
Decision Tree  
Random Forest  
XGBoost

Your final comparison table should look conceptually like:

| Model | Accuracy | Macro Precision | Macro Recall | Macro F1 | Viral Precision | Viral Recall | Viral F1 |
| ----- | ----- | ----- | ----- | ----- | ----- | ----- | ----- |
| Random Baseline |  |  |  |  |  |  |  |
| Logistic Regression |  |  |  |  |  |  |  |
| Decision Tree |  |  |  |  |  |  |  |
| Random Forest |  |  |  |  |  |  |  |
| XGBoost |  |  |  |  |  |  |  |

Populate the actual values only after running the experiments.

---

# **38\. Accuracy**

Accuracy answers:

> What percentage of all predictions were correct?

It is useful because your classes are approximately balanced.

However, it should not be your only metric.

---

# **39\. Precision**

For the viral class:

> When the model predicts a post is viral, how often is it actually viral?

This is important for a ranking system.

A low viral precision could cause the system to over-promote posts that are unlikely to perform well.

---

# **40\. Recall**

For the viral class:

> Of all genuinely viral posts, how many did the model identify?

High recall means the system finds more potential viral content.

---

# **41\. F1 Score**

F1 balances precision and recall.

For this project, pay particular attention to:

Viral F1

and:

Macro F1

Macro F1 is useful because it gives equal importance to all performance categories.

---

# **42\. Confusion Matrix**

Generate a confusion matrix for every major model.

You should especially examine:

Actual Viral → Predicted Low

and:

Actual Low → Predicted Viral

These represent two particularly important failure modes.

The first means the system misses potential viral content.

The second means the system may unnecessarily prioritize weak content.

---

# **43\. ROC-AUC**

ROC-AUC can be considered for the classification problem, but multiclass ROC-AUC requires an appropriate multiclass strategy.

Do not use it simply because it is a common ML metric.

Your primary metrics should remain:

Precision  
Recall  
F1  
Macro F1

with special attention to the viral class.

---

# **44\. Cross-Validation**

After establishing baseline models, use cross-validation to test whether the model is consistently performing well.

For non-temporal experiments:

Fold 1  
Fold 2  
Fold 3  
Fold 4  
Fold 5

The model is trained and validated repeatedly.

Then calculate the average performance.

For the final temporal evaluation, use a validation strategy that respects chronological order.

Do not allow future data to leak into earlier training periods.

---

# **45\. Hyperparameter Tuning**

After determining which algorithms are promising, tune their hyperparameters.

Recommended process:

Define search space  
       ↓  
Cross-validation  
       ↓  
Evaluate configurations  
       ↓  
Select best configuration  
       ↓  
Retrain  
       ↓  
Final test evaluation

Investigate:

GridSearchCV  
RandomizedSearchCV

Randomized search is often more efficient for XGBoost because its parameter space can become large.

---

# **46\. Avoid Test-Set Overfitting**

The test set should be treated as a final exam.

Do not repeatedly change your model based on test results.

Correct workflow:

Training  
   ↓  
Validation  
   ↓  
Model decisions  
   ↓  
Final model  
   ↓  
ONE final test evaluation

Otherwise, the test set effectively becomes part of the training process.

---

# **47\. Model Interpretability**

After identifying your strongest model, investigate why it makes predictions.

For tree-based models:

Feature Importance

can provide a first analysis.

Potential features might include:

follower\_count  
media\_type  
content\_category  
post\_hour  
hashtags\_count  
caption\_length

The actual ranking must come from the trained model.

---

# **48\. SHAP Analysis**

For a more advanced project, use SHAP.

SHAP can explain both:

### **Global behavior**

> Which features influence predictions across the dataset?

and:

### **Individual predictions**

> Why did the model predict this particular post as viral?

For example:

Prediction:  
Viral probability \= 0.72

Positive contributors:  
Reel  
Large follower count  
Certain posting hour

Negative contributors:  
Low hashtag count  
Certain category

These values are illustrative.

The actual explanations must come from your model.

---

# **49\. Feature Importance vs Causation**

This distinction must appear in your documentation.

If:

follower\_count

has high feature importance, you cannot conclude:

> Increasing followers causes virality.

You can conclude:

> Follower count contributes strongly to the model's prediction.

The model detects predictive relationships, not necessarily causal relationships.

---

# **50\. Viral Probability**

The model should provide probabilities rather than only labels.

For example:

Low       0.07  
Medium    0.18  
High      0.25  
Viral     0.50

The main value you extract is:

P(Viral) \= 0.50

This gives the system a continuous score.

That score is much more useful for ranking than simply:

Viral \= Yes

---

# **51\. Probability Calibration**

Because viral probability will be used as a ranking signal, investigate probability calibration.

A model that outputs:

90% viral probability

should ideally be making predictions that correspond to approximately 90% likelihood among similar cases.

Investigate:

Calibration curve  
Brier score  
CalibratedClassifierCV

This is an optional advanced component but strongly relevant to your project.

---

# **52\. The Viral Prediction Component**

At this point, the core system should look like:

                 POST FEATURES  
                       │  
                       ▼  
              PREPROCESSING  
                       │  
                       ▼  
                 XGBOOST  
                       │  
                       ▼  
             CLASS PROBABILITIES  
                       │  
        ┌──────────────┼──────────────┐  
        ▼              ▼              ▼  
       Low           High           Viral  
                                      │  
                                      ▼  
                               P(Viral)

---

# **53\. Prediction Interface**

Build a simple interface after the model works.

Inputs:

Account Type  
Follower Count  
Media Type  
Content Category  
Posting Hour  
Day of Week  
Caption Length  
Hashtag Count  
CTA

Output:

Predicted Performance:  
High

Viral Probability:  
XX%

Do not build the interface before the ML pipeline works.

The correct development order is:

Model first  
 ↓  
Validation  
 ↓  
Save model  
 ↓  
Interface

---

# **54\. Model Persistence**

Once the final model is selected, save:

Preprocessing pipeline  
\+  
Model

as a single reproducible pipeline where possible.

This allows:

Application Input  
       ↓  
Saved Pipeline  
       ↓  
Saved Model  
       ↓  
Prediction

instead of rebuilding the model every time.

Investigate:

joblib

for saving scikit-learn-compatible models.

---

# **55\. Content Ranking Layer**

Now move beyond prediction.

Your model answers:

> How likely is this post to become viral?

A feed-ranking system answers:

> Which post should this user see first?

These are not the same question.

---

# **56\. Virality Is Not Relevance**

Consider:

Post A:  
90% viral probability

Post B:  
60% viral probability

You might assume Post A should be shown first.

But suppose:

User likes gaming content.

Post A \= Cooking  
Post B \= Gaming

Post B could be more appropriate for that user.

Therefore:

Virality ≠ Personal Relevance

---

# **57\. Conceptual Ranking Architecture**

The ranking layer should therefore look like:

                   Candidate Posts  
                           │  
            ┌──────────────┴──────────────┐  
            │                             │  
            ▼                             ▼  
      Viral Predictor               User Relevance  
            │                             │  
            ▼                             ▼  
       P(Viral)                   P(User Engages)  
            │                             │  
            └──────────────┬──────────────┘  
                           ▼  
                    Ranking Function  
                           │  
                           ▼  
                     Ranked Posts  
                           │  
                           ▼  
                         Feed

---

# **58\. User Relevance Limitation**

Your current dataset does not appear to contain sufficient user-level behavior to train a genuine personalized relevance model.

A real system would need information such as:

user\_id  
post\_id  
likes  
shares  
saves  
watch history  
following relationships  
creator interactions  
content interests

Therefore, don't pretend that your current dataset can build a real personalized recommender.

Instead, simulate the ranking layer.

---

# **59\. Ranking Simulation**

Create candidate posts.

For example:

| Post | Viral Probability | Relevance | Freshness |
| ----- | ----- | ----- | ----- |
| A | 0.90 | 0.30 | 0.80 |
| B | 0.60 | 0.95 | 0.90 |
| C | 0.75 | 0.70 | 0.50 |

Then define an experimental ranking function:

Final Score \=  
α(Viral Probability)  
\+  
β(User Relevance)  
\+  
γ(Freshness)

The values of:

α  
β  
γ

are experimental.

They do not represent Instagram's actual ranking weights.

---

# **60\. Why Ranking Should Not Maximize Virality**

A naive system might use:

Final Score \= P(Viral)

This could create undesirable behavior.

The system might repeatedly prioritize:

* sensational content;  
* clickbait;  
* repetitive content;  
* controversial content;  
* content with high engagement but low relevance.

A more realistic objective is:

Maximize user value

rather than:

Maximize virality

---

# **61\. Future Ranking Architecture**

A more complete conceptual system could be:

                 Candidate Posts  
                         │  
          ┌──────────────┼──────────────┐  
          ▼              ▼              ▼  
      Virality       Relevance       Freshness  
       Model           Model           Model  
          │              │              │  
          └──────────────┼──────────────┘  
                         ▼  
                   Ranking Model  
                         │  
              ┌──────────┴──────────┐  
              ▼                     ▼  
          Safety                 Diversity  
          Filter                 Rules  
              │                     │  
              └──────────┬──────────┘  
                         ▼  
                    Final Feed

This is much closer to the architecture of a large-scale recommendation system conceptually.

---

# **62\. Early Engagement Extension**

One of the strongest future extensions is to introduce early engagement.

Instead of:

Predict before publication

you could predict:

Publish  
   ↓  
First 5 minutes  
   ↓  
Early engagement  
   ↓  
Viral prediction  
   ↓  
Increase distribution if justified

Potential features:

likes per minute  
comments per minute  
shares per minute  
saves per minute  
reach growth  
engagement velocity

This introduces a much more meaningful concept:

> **Engagement velocity**

rather than simply total engagement.

---

# **63\. Why Engagement Velocity Matters**

Consider two posts.

### **Post A**

1,000 likes  
after 24 hours

### **Post B**

1,000 likes  
after 10 minutes

They have the same total likes.

But Post B has much stronger growth velocity.

A real-time distribution system would potentially care about this difference.

Your current dataset does not appear to provide sufficiently granular timestamps for these events, so this should remain a future extension unless additional data becomes available.

---

# **64\. Potential Advanced Version**

A future architecture could become:

Post Published  
      ↓  
Initial Distribution  
      ↓  
Collect Early Signals  
      ↓  
Feature Extraction  
      ↓  
Virality Model  
      ↓  
P(Viral)  
      ↓  
Ranking Model  
      ↓  
Additional Distribution  
      ↓  
Collect New Signals  
      ↓  
Update Prediction  
      ↓  
Repeat

This creates a feedback loop.

---

# **65\. Feedback Loop Consideration**

There is an important problem here.

If the platform gives a post more exposure because the model predicts it will perform well:

Prediction  
   ↓  
More exposure  
   ↓  
More engagement  
   ↓  
Better performance

then the model's prediction itself influences the outcome.

This is called a **feedback loop**.

Therefore, a production system cannot simply assume:

> Predicted viral → show more → therefore prediction was correct.

The system needs controlled experiments and careful causal evaluation.

---

# **66\. Offline Evaluation vs Real-World Evaluation**

Your project primarily performs:

> **Offline evaluation**

Meaning:

Historical dataset  
      ↓  
Train model  
      ↓  
Predict held-out data  
      ↓  
Measure performance

A real platform would additionally need:

> **Online evaluation**

For example:

Model A  
vs.  
Model B

on actual users.

This could involve controlled experiments such as A/B testing.

You will not perform this in your project, but it should be discussed as a limitation and future requirement.

---

# **67\. Recommended Experiments**

Your final project should contain multiple experiments.

## **Experiment 1 — Baseline**

Random/majority baseline

Purpose:

Establish minimum expected performance.

---

## **Experiment 2 — Logistic Regression**

Pre-publication features

Purpose:

Establish simple ML baseline.

---

## **Experiment 3 — Decision Tree**

Pre-publication features

Purpose:

Test nonlinear relationships.

---

## **Experiment 4 — Random Forest**

Pre-publication features

Purpose:

Test ensemble tree learning.

---

## **Experiment 5 — XGBoost**

Pre-publication features

Purpose:

Test gradient boosting.

---

## **Experiment 6 — Leakage Experiment**

Pre-publication  
\+  
post-publication features

Purpose:

Demonstrate data leakage.

---

## **Experiment 7 — Early Signal Experiment**

If additional data becomes available:

Early engagement features

Purpose:

Test whether early behavior provides stronger viral prediction.

---

# **68\. Expected Experimental Scenarios**

There are three possible outcomes.

## **Scenario A — Strong Prediction**

Example:

Random baseline \= 25%  
XGBoost \= 65%

Interpretation:

The selected features contain meaningful predictive information.

---

## **Scenario B — Moderate Prediction**

Example:

Random baseline \= 25%  
XGBoost \= 40%

Interpretation:

The features contain some useful information but are not sufficient for highly reliable prediction.

---

## **Scenario C — Near-Random Prediction**

Example:

Random baseline \= 25%  
XGBoost ≈ 25%

Interpretation:

The available pre-publication features contain insufficient information to reliably distinguish performance classes.

This is not necessarily a failed project.

It may demonstrate that:

> Virality cannot be reliably predicted from the available metadata alone.

---

# **69\. Preliminary Observation**

An initial experiment using only the pre-publication feature set produced performance close to the four-class random baseline.

This suggests that the current dataset may not contain sufficient predictive information for strong pre-publication viral classification.

This observation should be verified using your complete experimental pipeline rather than treated as the final result.

If the result remains near baseline, this becomes an important finding of the study.

---

# **70\. Why the Dataset May Be Insufficient**

A real viral prediction system may require:

### **User behavior**

likes  
shares  
saves  
watch history

### **Early engagement**

engagement velocity

### **Video behavior**

watch time  
completion rate  
replays  
skips

### **Content information**

image  
video  
audio  
caption semantics

### **User-content relationships**

creator affinity  
topic affinity  
previous interactions

Your current dataset contains only a subset of these.

---

# **71\. Feature Expansion Roadmap**

If you want to improve the project later:

## **Level 1**

Add:

post timing  
historical account performance

## **Level 2**

Add:

early engagement

## **Level 3**

Add:

caption NLP

## **Level 4**

Add:

image/video embeddings

## **Level 5**

Add:

user behavior

## **Level 6**

Develop:

personalized recommendation

---

# **72\. System Architecture**

The complete conceptual architecture is:

                        DATA  
                          │  
                          ▼  
                 Data Preprocessing  
                          │  
                          ▼  
                  Feature Engineering  
                          │  
                          ▼  
                 Machine Learning Model  
                          │  
                          ▼  
                 Performance Probability  
                          │  
                          ▼  
                     P(Viral)  
                          │  
             ┌────────────┴────────────┐  
             │                         │  
             ▼                         ▼  
      User Relevance               Freshness  
             │                         │  
             └────────────┬────────────┘  
                          ▼  
                   Ranking Function  
                          │  
                          ▼  
                   Ranked Candidates  
                          │  
                          ▼  
                     Feed System

---

# **73\. Software Architecture**

For a basic implementation:

Python  
│  
├── pandas  
├── NumPy  
├── scikit-learn  
├── XGBoost  
├── Matplotlib  
├── Seaborn  
└── SHAP

Optional application:

Streamlit

or another lightweight web framework.

---

# **74\. Development Environment**

Recommended:

Python 3.x  
VS Code  
Jupyter Notebook  
Google Colab

Use a virtual environment if developing locally.

The project should maintain a requirements file containing the libraries used.

---

# **75\. Project Directory**

Recommended structure:

instagram-viral-prediction/  
│  
├── data/  
│   └── Instagram\_Analytics.csv  
│  
├── notebooks/  
│   ├── 01\_data\_understanding.ipynb  
│   ├── 02\_eda.ipynb  
│   ├── 03\_preprocessing.ipynb  
│   ├── 04\_modeling.ipynb  
│   ├── 05\_explainability.ipynb  
│   └── 06\_ranking\_simulation.ipynb  
│  
├── src/  
│   ├── preprocessing.py  
│   ├── features.py  
│   ├── models.py  
│   └── evaluation.py  
│  
├── models/  
│  
├── results/  
│  
├── requirements.txt  
│  
└── README.md

For a class project, you can simplify this and use fewer files.

---

# **76\. Notebook 1 — Data Understanding**

The notebook should contain:

1\. Import libraries  
2\. Load dataset  
3\. Display sample records  
4\. Inspect dimensions  
5\. Inspect column names  
6\. Inspect data types  
7\. Inspect missing values  
8\. Inspect duplicates  
9\. Inspect unique categorical values  
10\. Analyze target distribution

Output:

> A clear understanding of the dataset.

---

# **77\. Notebook 2 — EDA**

Include:

1\. Numerical distributions  
2\. Categorical distributions  
3\. Target distribution  
4\. Media type vs performance  
5\. Category vs performance  
6\. Posting time vs performance  
7\. Follower count vs performance  
8\. Caption length vs performance  
9\. Hashtag count vs performance  
10\. Correlation analysis where appropriate

Output:

> Evidence-based observations about the dataset.

---

# **78\. Notebook 3 — Preprocessing**

Document:

1\. Target definition  
2\. Feature selection  
3\. Leakage removal  
4\. Feature engineering  
5\. Categorical encoding  
6\. Numerical preprocessing  
7\. Train/test strategy  
8\. Pipeline construction

Output:

X  
y  
preprocessing pipeline

---

# **79\. Notebook 4 — Modeling**

Structure:

1\. Baseline  
2\. Logistic Regression  
3\. Decision Tree  
4\. Random Forest  
5\. XGBoost  
6\. Cross-validation  
7\. Hyperparameter tuning  
8\. Model comparison  
9\. Final model

---

# **80\. Notebook 5 — Explainability**

Structure:

1\. Feature importance  
2\. SHAP global analysis  
3\. SHAP individual prediction  
4\. Viral prediction examples

Output:

> Explanation of why the model predicts certain posts as viral.

---

# **81\. Notebook 6 — Ranking Simulation**

Structure:

1\. Load trained model  
2\. Generate candidate posts  
3\. Generate viral probabilities  
4\. Generate/define simulated relevance  
5\. Calculate ranking score  
6\. Sort candidates  
7\. Display simulated feed

Output:

> Demonstration of how the ML prediction could contribute to content ranking.

---

# **82\. Application Development**

Only after the model is finalized should you build the application.

Application flow:

User enters post information  
          ↓  
Preprocessing  
          ↓  
ML Model  
          ↓  
Class probabilities  
          ↓  
Viral probability  
          ↓  
Display prediction

Example output:

Predicted Performance: High

Low:       6%  
Medium:   14%  
High:     31%  
Viral:    49%

---

# **83\. Ranking Demonstration**

The application can optionally include a second screen:

Candidate Posts

Post A → Viral probability: 82%  
Post B → Viral probability: 64%  
Post C → Viral probability: 77%  
Post D → Viral probability: 41%

Then demonstrate:

Viral score  
\+  
Relevance score  
\+  
Freshness  
\=  
Final ranking

---

# **84\. Model Deployment**

The trained model can be serialized.

Architecture:

Training Environment  
        ↓  
Train Model  
        ↓  
Evaluate  
        ↓  
Save Pipeline  
        ↓  
Application  
        ↓  
Load Pipeline  
        ↓  
Prediction

The deployed application should never retrain the model every time a user submits a prediction.

---

# **85\. Monitoring Considerations**

If this were deployed in production, the model would need monitoring.

Monitor:

Prediction distribution  
Actual performance  
Model accuracy  
Feature distribution  
Data drift  
Concept drift

Social-media trends change rapidly.

For example:

2026 behavior

may not resemble:

2027 behavior

Therefore, periodic retraining would likely be necessary.

---

# **86\. Concept Drift**

The relationship between features and virality can change.

For example:

2025:  
Reels strongly associated with viral performance

2027:  
Another content format becomes dominant

A model trained permanently on old data may become less accurate.

This is called **concept drift**.

---

# **87\. Data Drift**

The input distribution can also change.

For example:

Average followers in training:  
20,000

Average followers later:  
100,000

The model is now receiving data unlike what it learned from.

This is data drift.

Both should be considered in a production system.

---

# **88\. Ethical Considerations**

A viral optimization system can create unintended consequences.

If the system optimizes purely for engagement, it could favor:

* sensationalism;  
* misinformation;  
* clickbait;  
* controversy;  
* repetitive content;  
* emotionally manipulative content.

Therefore:

High viral probability

should never automatically mean:

Maximum distribution

A real system would need additional constraints.

---

# **89\. Safety and Quality Layer**

A more complete conceptual architecture includes:

Viral Prediction  
       \+  
Relevance  
       \+  
Quality  
       \+  
Safety  
       \+  
Diversity  
       ↓  
Ranking

This prevents the ranking objective from becoming:

MAXIMIZE ENGAGEMENT AT ALL COSTS

---

# **90\. Limitations**

## **90.1 Dataset Limitation**

The dataset contains approximately 30,000 posts, which is useful for a class project but extremely small compared with the volume processed by a major social media platform.

---

## **90.2 User-Level Limitation**

The dataset does not contain detailed individual user behavior.

Therefore, it cannot train a genuine personalized feed recommendation model.

---

## **90.3 Content Understanding Limitation**

The dataset contains metadata but does not appear to provide full multimodal representations of:

images  
videos  
audio  
semantic caption content

Therefore, the model cannot deeply understand the actual content.

---

## **90.4 Temporal Limitation**

The dataset covers approximately one year.

Social media trends change over time.

---

## **90.5 Target Definition**

"Viral" is determined by the dataset's performance label.

It may not correspond exactly to how an actual platform defines viral content.

---

## **90.6 Causality**

The model identifies predictive relationships.

It does not prove that changing a feature will cause a post to become viral.

---

# **91\. Important Distinction From Meta's Actual Algorithm**

The final documentation should explicitly state:

> This project does not attempt to reproduce Instagram's proprietary recommendation or ranking algorithm.

Instead:

> The project develops an experimental viral-performance classifier and demonstrates how its output could theoretically be incorporated into a simplified content-ranking architecture.

This is important for technical accuracy.

---

# **92\. What a Real Platform Would Need**

A production-scale system would likely require additional information such as:

User behavior  
Creator relationships  
Watch time  
Completion rate  
Early engagement  
Content embeddings  
Historical interaction  
Session context  
Device/context information  
Content quality  
Safety signals

The project should identify these as future data requirements.

---

# **93\. Final Technical Pipeline**

Your completed system should ultimately represent:

                   INSTAGRAM DATA  
                           │  
                           ▼  
                   DATA VALIDATION  
                           │  
                           ▼  
                    DATA CLEANING  
                           │  
                           ▼  
                  LEAKAGE DETECTION  
                           │  
                           ▼  
                 FEATURE ENGINEERING  
                           │  
                           ▼  
                 PREPROCESSING PIPELINE  
                           │  
                           ▼  
                 TEMPORAL DATA SPLIT  
                           │  
                           ▼  
                 MACHINE LEARNING  
                           │  
          ┌────────────────┼────────────────┐  
          ▼                ▼                ▼  
      Logistic         Random Forest     XGBoost  
     Regression  
          └────────────────┼────────────────┘  
                           ▼  
                    MODEL EVALUATION  
                           │  
                           ▼  
                  BEST MODEL SELECTION  
                           │  
                           ▼  
                 VIRAL PROBABILITY  
                           │  
                           ▼  
                  EXPLAINABILITY  
                           │  
                           ▼  
                  RANKING SIMULATION  
                           │  
             ┌─────────────┼─────────────┐  
             ▼             ▼             ▼  
          Virality      Relevance     Freshness  
             └─────────────┼─────────────┘  
                           ▼  
                    FINAL SCORE  
                           │  
                           ▼  
                     RANKED FEED

---

# **94\. Complete Development Roadmap**

Follow these steps in this exact order.

## **Stage 1 — Understand**

Dataset  
 ↓  
Columns  
 ↓  
Data types  
 ↓  
Target  
 ↓  
Missing values  
 ↓  
Duplicates

Deliverable:

**Data Understanding Report**

---

## **Stage 2 — Investigate**

EDA  
 ↓  
Performance patterns  
 ↓  
Feature relationships

Deliverable:

**EDA Notebook**

---

## **Stage 3 — Define**

Prediction moment  
 ↓  
Viral definition  
 ↓  
Feature inclusion  
 ↓  
Leakage policy

Deliverable:

**Feature Selection Document**

---

## **Stage 4 — Prepare**

Cleaning  
 ↓  
Feature engineering  
 ↓  
Encoding  
 ↓  
Scaling  
 ↓  
Pipeline

Deliverable:

**Preprocessing Pipeline**

---

## **Stage 5 — Baseline**

Random baseline  
 ↓  
Logistic Regression

Deliverable:

**Baseline Results**

---

## **Stage 6 — Compare**

Decision Tree  
 ↓  
Random Forest  
 ↓  
XGBoost

Deliverable:

**Model Comparison**

---

## **Stage 7 — Optimize**

Cross-validation  
 ↓  
Hyperparameter tuning  
 ↓  
Final model

Deliverable:

**Optimized Model**

---

## **Stage 8 — Evaluate**

Accuracy  
Precision  
Recall  
F1  
Macro F1  
Confusion Matrix  
Viral Precision  
Viral Recall  
Viral F1

Deliverable:

**Final Evaluation Report**

---

## **Stage 9 — Explain**

Feature importance  
 ↓  
SHAP  
 ↓  
Individual predictions

Deliverable:

**Model Interpretation**

---

## **Stage 10 — Predict**

Post information  
 ↓  
Model  
 ↓  
Performance probability  
 ↓  
Viral probability

Deliverable:

**Viral Prediction Module**

---

## **Stage 11 — Rank**

Viral probability  
 \+  
Simulated relevance  
 \+  
Freshness  
 ↓  
Ranking score  
 ↓  
Sorted posts

Deliverable:

**Feed Ranking Simulation**

---

## **Stage 12 — Analyze**

Answer:

Can virality be predicted?  
Which model performs best?  
Which features matter?  
What causes errors?  
Does pre-publication information provide enough signal?  
What information is missing?

Deliverable:

**Final Analysis**

---

# **95\. Final Deliverables**

Your finished project should contain:

### **1\. Dataset**

Instagram\_Analytics.csv

### **2\. EDA**

01\_data\_understanding.ipynb  
02\_eda.ipynb

### **3\. ML Pipeline**

03\_preprocessing.ipynb  
04\_modeling.ipynb

### **4\. Explainability**

05\_explainability.ipynb

### **5\. Ranking**

06\_ranking\_simulation.ipynb

### **6\. Trained Model**

saved preprocessing pipeline  
saved classifier

### **7\. Application**

viral prediction interface

### **8\. Documentation**

technical documentation  
research paper  
README

### **9\. Results**

model comparison  
confusion matrices  
feature importance  
SHAP analysis  
ranking demonstration

---

# **96\. Recommended Final Project Scope**

For your current skill level, do not attempt to build the entire production architecture.

Your core project should be:

                   CORE PROJECT

Instagram Dataset  
       ↓  
EDA  
       ↓  
Leakage Analysis  
       ↓  
Pre-publication Features  
       ↓  
Classification  
       ↓  
Logistic Regression  
Decision Tree  
Random Forest  
XGBoost  
       ↓  
Model Comparison  
       ↓  
Best Model  
       ↓  
P(Viral)  
       ↓  
Prediction Interface

Then add:

                   EXTENSION

P(Viral)  
    \+  
Simulated Relevance  
    \+  
Freshness  
    ↓  
Ranking Score  
    ↓  
Simulated Feed

This keeps the actual ML project manageable while still allowing you to demonstrate your larger idea.

---

# **97\. Final Research Concept**

The project should ultimately investigate the following:

               CAN WE PREDICT VIRALITY?  
                           │  
                           ▼  
              PRE-PUBLICATION FEATURES  
                           │  
                           ▼  
                  MACHINE LEARNING  
                           │  
                           ▼  
                   P(VIRAL)  
                           │  
                           ▼  
              IS THE PREDICTION USEFUL?  
                           │  
                           ▼  
               CONTENT RANKING SIGNAL  
                           │  
                           ▼  
             VIRALITY \+ USER RELEVANCE  
                           │  
                           ▼  
                    RANKED FEED

The central scientific question is not:

> "Can XGBoost predict viral posts?"

It is:

> **"How much information about future Instagram post virality is contained in the features available before significant user engagement occurs?"**

That framing gives you a much stronger machine learning project because it allows you to investigate the **limits of prediction**, not just chase a high accuracy score.

---

# **98\. Recommended Next Development Step**

Do not begin with model training yet.

Your immediate task should be:

DATASET  
   ↓  
LIST ALL 23 COLUMNS  
   ↓  
CLASSIFY EACH COLUMN  
   ↓  
WHEN IS THIS INFORMATION AVAILABLE?  
   ↓  
PREDICTOR OR OUTCOME?  
   ↓  
KEEP / REMOVE

Once that is complete, proceed to:

EDA  
   ↓  
Leakage Audit  
   ↓  
Feature Engineering  
   ↓  
Preprocessing  
   ↓  
Baseline  
   ↓  
Models

This order is important. If you train XGBoost first and only later think about what the features mean, you risk building a model that achieves impressive metrics but does not actually solve the problem you intended to solve.

