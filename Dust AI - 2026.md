# Dust AI – an AI quoting assistant for machine shops (2026)

Dust AI is the startup I am building. It is an AI assistant that helps machining and metal fabrication shops ("usinagem" and "caldeiraria" in Brazil) answer quote requests.

The code is in the folder [`agente industial`](agente%20industial/). Its README (in Portuguese) explains how to run it.

## The initiative

Getting a price for a custom metal part usually works like this: a customer sends a drawing or a photo, and someone at the shop reads it, works out the material, the machines and the hours, and then calculates the price. This takes time, and it depends on one experienced person.

In the USA there are already companies using AI for this. In Brazil I didn't find one, so I decided to build a version for Brazilian shops: in Portuguese, with the words people really use on the shop floor, and with each shop's own prices.

I am not a shop owner or an estimator. That is why the project never uses my own numbers: every price comes from the shop's own settings.

## Who it is for

The project has two chat screens:

- **Customer screen:** the person who needs a part. Dust AI answers questions, reads the drawing, asks for the missing information and can calculate the weight of the raw material. It never gives a price and never makes promises on behalf of the shop.
- **Shop team screen:** the estimator. Here Dust AI has the full calculator and builds the quote: material, machine hours, setup, taxes and margin, with every step of the calculation shown.

## The main design decision: the AI reads, the code calculates

Language models are good at understanding text and images, but they can make mistakes with numbers, and a wrong price is a real problem for a business. So I split the work:

1. The AI understands the request (text, photo or PDF drawing) and fills in a form: material, dimensions, quantity, machines and times.
2. A normal Python calculator does the math, using the values in the shop's settings file.
3. The calculation is shown in a separate block written by the calculator, not retyped by the AI.

The AI never even sees the prices in R$. It only chooses keys like `torno_cnc` or `aco_1045`.

## What it can do today

- Chat in Portuguese, with a warm tone for customers and a direct tone for the shop team.
- Read photos (JPG, PNG, WebP) and PDF drawings, and start by saying what it read so the person can confirm it. Images can also be pasted straight into the chat.
- Calculate the weight of bars, tubes and blocks for many materials.
- Build a full quote for the shop team, with a step-by-step breakdown.
- Answer technical questions ("what is P20 steel?", "what does h7 mean?") using a glossary of shop-floor terms, without pushing the person to ask for a quote.

## Safety rails

The most important rule of the project is **nothing invented**. Some ways it is enforced in the code:

- Every R$ value in an answer must come from the calculator or from the person. If not, the AI has to redo the answer.
- If the AI changes a value from the shop's settings (for example the machine hour price), that number must appear in what the person wrote. Otherwise the calculator refuses.
- When someone sends a file, the answer must say what was read (with the numbers) before asking anything else.
- On the customer screen, the weight is calculated only if the customer asked for it.
- If Google's AI is slow or overloaded, Dust AI switches to a backup model.

## Technologies

- **Python** with **FastAPI** (web server) and **Pydantic** (data checking)
- **Google Gemini** (`gemini-3.5-flash`, with `gemini-3.5-flash-lite` as backup), free tier
- **HTML, CSS and JavaScript** for the chat screen, built mobile first
- **pytest**: 56 automated tests for the calculator, the tools, the instructions and the screens
- A settings file per shop in **TOML** format

I built it with the help of Claude Code, an AI coding assistant. I made the product decisions, defined the rules and tested the answers.

## How I tested it

Besides the automated tests, I kept a set of real conversations with expected answers: a pin, a bushing, a flange, a grinding job, a shaft and a mold part from a drawing used at SENAI (a Brazilian technical school). After each change I ran all of them again and compared the prices with the expected ones. In the last run, every price matched.

All prices in the project are **fictitious**, made only for testing.

## What I learned

- **Writing a rule in the instructions is not enough.** Several times the AI ignored a rule ("say what you read in the drawing first") about half of the time. The fix that worked was a check in the code that sends the answer back when the rule is broken.
- **Small details matter in this field.** "h7" is a tolerance for a shaft and "H7" is for a hole. The AI mixed them up, so I added this to the glossary.
- **Free plans have real limits.** The free tier of the AI was sometimes slow, overloaded or out of quota. I added automatic switching to a backup model, but the real fix is a paid plan.
- **Privacy comes first.** On the free plan, Google can use the conversations, so I only test with fictitious data and test drawings.
- **Every new feature needs a test.** Running the same conversations again after every change showed problems that I would not have noticed.

## Current status

This is a prototype. It runs on my computer and has not been used by a real shop yet. Before that, it needs:

- a password for the shop team screen
- a paid AI plan, so real customer data stays private
- the real prices and machines of a partner shop

## Next steps

1. First test with a real machine shop
2. Technical advisor for customers, with ideas to make a part cheaper
3. Dust AI visual identity
4. Quote as a PDF, ready to send
5. Saved conversation history
6. A bigger knowledge base (old quotes and similar jobs)
7. WhatsApp integration
