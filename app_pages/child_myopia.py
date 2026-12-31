import streamlit as st

from ai.dataset_models import CHILD_AGES, metrics, predict_child
from components.ui import disclaimer_box, footer, page_header, page_theme, require_disclaimer

page_theme("glass")
page_header("Child myopia risk", "For parents of children aged 5 to 9 who see well now.", "eye", "teal", art="test:glasses")
require_disclaimer()

m = metrics().get("child")
if not m:
    st.warning("The trained model is not installed. Run scripts/train_models.py.")
    footer()
    st.stop()

st.warning("This is a weak, experimental model. Use it as a teaching example, not to decide about your child's care.",
           title="Experimental", icon=":material/science:")
with st.form("child_myopia_form"):
    st.markdown("**A parent should answer.** Hours are per **week**, outside school.")
    c1, c2 = st.columns(2)
    age = c1.number_input("Child's age", *CHILD_AGES, 7, key="cm_age")
    sex = c2.segmented_control("Sex", ["Girl", "Boy"], default="Girl", required=True, key="cm_sex")
    c1, c2, c3 = st.columns(3)
    sport = c1.number_input("Sport and outdoor play (hours)", 0, 45, 10, key="cm_sport")
    read = c2.number_input("Reading for pleasure (hours)", 0, 20, 3, key="cm_read")
    comp = c3.number_input("Computer or phone (hours)", 0, 30, 2, key="cm_comp")
    study = c1.number_input("Homework and study (hours)", 0, 15, 1, key="cm_study")
    tv = c2.number_input("TV (hours)", 0, 31, 8, key="cm_tv")
    parents = st.pills("Which parents are short-sighted (minus glasses)?", ["Mother", "Father"], selection_mode="multi", key="cm_parents")
    go = st.form_submit_button("Estimate risk group", type="primary")

if go:
    r = predict_child({"age": age, "female": sex == "Girl", "sporthr": sport, "readhr": read, "comphr": comp, "studyhr": study,
                       "tvhr": tv, "mommy": "Mother" in (parents or []), "dadmy": "Father" in (parents or [])})
    if r is None:
        st.error("The trained model could not be loaded. Run scripts/train_models.py.")
    else:
        with st.container(key="glass_cm_result"):
            st.subheader("Higher-risk group" if r["higher_risk"] else "Lower-risk group")
            st.markdown(f"In the study, about **{r['group_rate'] * 100:.0f} in 100** children in this group became short-sighted "
                        f"within five years. In the other group it was about "
                        f"{(m['rate_low'] if r['higher_risk'] else m['rate_high']) * 100:.0f} in 100.")
            st.markdown("Whatever the group, regular eye checks and time outdoors are sensible for every child.")
            st.caption("Your answers are not saved.")

with st.expander("How it works and how good it is"):
    t = m["test"]
    st.markdown(f"""- Learned from {m['children']} children in the Orinda Longitudinal Study of Myopia (USA); {m['became_myopic']} became short-sighted.
- None of them was short-sighted at the start, so it does not apply to a child who already is.
- Tested on {m['test_children']} children it had not seen: ROC AUC {t['roc_auc']:.2f}, likely between {m['test_auc_95ci'][0]:.2f} and {m['test_auc_95ci'][1]:.2f}. 0.50 is guessing and 1.00 is perfect.
- Most children it places in the higher-risk group will **not** become short-sighted.
- The children were American and studied from 1989 on, before smartphones. Results may differ for your child.""")
disclaimer_box()
footer()
