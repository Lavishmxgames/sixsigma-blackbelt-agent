Español: [glossary.es.md](glossary.es.md)

# Glossary

* Terms used by the agent, the templates and the checklists
* Sorted alphabetically by the English term. The Spanish term is in parentheses
* Minitab and most books use the English term, and the team works in Spanish
* When the term is the same in both languages, the parentheses hold the Spanish acronym when there is one
* This glossary is for people. The agent does not read it
* Thresholds and limits are not repeated here, so they cannot drift. The source of truth is `conocimiento/`

* **5 whys** (5 porqués): A technique that asks why several times to reach a root cause. Each answer needs evidence.
* **Alpha (α)** (Alfa): The risk accepted of rejecting H0 when it is true. The default is 0.05.
* **Alternative hypothesis (H1)** (Hipótesis alternativa): What you want to show: that there is a difference or an effect.
* **ANOVA**: Analysis of variance. It compares the means of 3 or more groups with one test.
* **Baseline** (Línea base): The performance of the metric before improving. Without it an improvement cannot be shown.
* **Black Belt**: A Six Sigma expert who leads complex projects and coaches the Green Belts.
* **C&E matrix** (Matriz causa-efecto): It rates how much each input (X) weighs on the outputs the customer cares about, to prioritize.
* **Champion**: The manager who sponsors the project, removes obstacles and signs the charter.
* **Chi-square** (Chi-cuadrada): A test that checks whether two categorical variables are independent.
* **Common cause** (Causa común): Natural variation of the process, always present. Reducing it requires changing the process.
* **Control chart** (Carta de control): A chart of data over time with control limits. It shows whether the process is stable.
* **Control plan** (Plan de control): It says what is measured, how, how often, who is responsible and what to do if something goes out.
* **Cp**: Potential capability. It compares the width of the specification with the within subgroup variation, ignoring centering.
* **Cpk**: Actual short term capability. It considers centering: it is the smaller of the upper side (USL minus the mean, divided by 3σ) and the lower side (the mean minus LSL, divided by 3σ), with the within subgroup σ. The value expected is in `conocimiento/`.
* **CTQ**: Critical to quality. A measurable characteristic the customer sees as essential, with its specification.
* **DFSS**: Design for Six Sigma. An approach to design new processes or products. DMADV is its most used method.
* **DMADV**: Define, Measure, Analyze, Design and Verify. A method to design something new.
* **DMAIC**: Define, Measure, Analyze, Improve and Control. A method to improve an existing process.
* **DOE**: Design of experiments. It changes several factors at once to see their effect and interactions.
* **DPMO**: Defects per million opportunities: defects divided by (units times opportunities per unit), times 1,000,000. The sigma level comes from it.
* **DPU**: Defects per unit: defects divided by units inspected.
* **FMEA** (AMEF): Failure mode and effects analysis. It rates severity, occurrence and detection to rank risks.
* **Gage R&R**: A repeatability and reproducibility study of a continuous measurement system. The result falls in one of three zones: acceptable, conditional and not acceptable. The limits of each zone are in `conocimiento/`.
* **Green Belt**: A trained person who leads a limited scope Six Sigma project alongside their regular job.
* **Hard savings** (Ahorro duro): A real, provable cut in spending that shows in the income statement. Finance validates it.
* **I-MR chart** (Carta I-MR): Individuals and moving range chart, for continuous data with a subgroup of 1.
* **Ishikawa diagram** (Diagrama de Ishikawa): A cause and effect, or fishbone, diagram that sorts possible causes into the 6Ms.
* **Kano model** (Kano): A model that sorts customer needs into basic, performance and delight.
* **Kappa**: A measure of agreement between appraisers on attribute data. It is required for each appraiser and for the system as a whole. The minimum value is in `conocimiento/`.
* **Lower specification limit (LSL)** (Límite de especificación inferior, LIE): The lowest acceptable value of a characteristic, according to the customer.
* **MSA**: Measurement system analysis. It checks that the data can be trusted before it is analyzed.
* **ndc**: Number of distinct categories the measurement system can tell apart. The minimum value is in `conocimiento/`.
* **Normality** (Normalidad): That the data follow a normal distribution. It is checked before capability and parametric tests.
* **Null hypothesis (H0)** (Hipótesis nula): What is assumed true at the start: that there is no difference or effect.
* **p chart** (Carta p): A chart of the proportion of defective units, with a variable subgroup size.
* **p-value** (Valor p): The probability of a result this extreme if H0 were true. If it is below α, H0 is rejected.
* **Pareto chart** (Pareto): It sorts categories from largest to smallest and shows the cumulative total. It helps pick the few that cause most of the effect.
* **Pilot** (Piloto): A small scale test of the solution, with data, before rolling it out to the whole process.
* **Poka-yoke**: A mistake proofing control that prevents or detects a defect on the spot.
* **Power** (Potencia): The probability of detecting an effect that really exists. The minimum value is in `conocimiento/`.
* **Pp**: Potential performance, long term. It compares the width of the specification with the overall variation, ignoring centering.
* **Ppk**: Actual performance, long term. It considers centering: it is the smaller of the upper and the lower side, with the overall standard deviation, not the within subgroup one. The value expected is in `conocimiento/`.
* **Project charter** (Charter): The project document: problem, metric, goal, scope, team and schedule.
* **Pugh matrix** (Matriz de Pugh): It compares alternatives against a reference using weighted criteria.
* **QFD**: Quality function deployment, or House of Quality. It links customer needs to technical requirements.
* **RACI**: A role matrix: who does it (R), who is accountable (A), who is consulted (C) and who is informed (I).
* **Regression** (Regresión): A model that relates an output (Y) to one or more inputs (X) and measures how much they explain (R²).
* **Repeatability** (Repetibilidad): Variation when the same person measures the same part several times with the same instrument.
* **Reproducibility** (Reproducibilidad): Variation between people who measure the same parts with the same instrument.
* **Root cause** (Causa raíz): The underlying cause of a problem. It is verified with data, not opinion.
* **RPN** (NPR): Risk priority number of the FMEA: severity times occurrence times detection.
* **Sample size** (Tamaño de muestra): How much data is needed to detect a difference that matters with the desired power.
* **Scope** (Alcance): What is in and what is out of the project. It is set in the charter.
* **Sigma level** (Nivel sigma): The long term Z of the process, taken from its DPMO, plus 1.5 to express it short term, as the `sigma` command does.
* **SIPOC**: A high level map with suppliers, inputs, process, outputs and customers.
* **Soft savings** (Ahorro suave): A benefit that does not lower spending by itself, such as freed time or avoided cost. It is not added to hard savings.
* **Special cause** (Causa especial): Variation with an identifiable cause that is not a normal part of the process. The control chart flags it.
* **Stability** (Estabilidad): A process is stable when it has only common causes. It is checked with a control chart before capability is calculated.
* **t-test** (Prueba t): It compares a mean with a target, two means with each other, or paired before and after data.
* **Tollgate**: A review that decides whether a project moves to the next phase, based on a checklist.
* **u chart** (Carta u): A chart of defects per unit, with a variable subgroup size.
* **Upper specification limit (USL)** (Límite de especificación superior, LSE): The highest acceptable value of a characteristic, according to the customer.
* **VOC**: Voice of the customer: what the customer says they need, in their own words.
* **Xbar-R chart** (Carta Xbar-R): A chart of means and ranges for subgroups of 2 to 9 continuous data points.
* **Xbar-S chart** (Carta Xbar-S): A chart of means and standard deviations for subgroups of 10 or more continuous data points.
* **Y = f(X)**: The output (Y) depends on the inputs (X). Analyze looks for the vital few Xs.
