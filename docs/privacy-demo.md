# Showing privacy in three minutes

Start it on your own machine: `LG_ACCOUNTS=1 bash run_api.sh`, and the web app as usual.

1. **Privacy, Try the masking.** Press "Check the text". The password and the address are replaced. Say: "This happens for every request, in the one function that calls a model."
2. **Create a workspace** and upload a small COBOL program with an email address in a comment. It starts as Restricted, because of what was found.
3. **Open it in Modernize** and start the pipeline. Parsing, rules and risk work. Conversion does not reach the model, and the screen says why.
4. **Copy the address of the project** into a private browser window: "There is no project ...". Another workspace gets the same answer.
5. **Back in Privacy**, show the history, the storage and "Delete".

If asked:
- *Is masking enough?* No. It finds known patterns. Code that must not leave needs a local model.
- *Do uploaded programs run on the public server?* No. There is no isolated worker for them yet.
- *Do you use machine learning?* We trained a ranking of tests and measured it on programs it had not seen. It was worse than our simple order (0.824 against 0.874), so it is not in the product.
