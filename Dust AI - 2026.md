# Dust AI – my AI quoting assistant for machine shops (2026)

Dust AI is the startup I'm building. It's an AI assistant that helps machining and metal fabrication shops answer quote requests from their customers.

My code is in the folder [`agente industial`](agente%20industial/), and its README explains how to run it.

## Why I started this project

When someone needs a custom metal part, they usually send a drawing or a photo to a shop. Then someone at the shop has to read it, figure out the material, the machines and the hours, and calculate the price by hand. This takes time and depends on one experienced person.

I found out that in the USA there are already companies using AI to do this. In Brazil, I couldn't find anything like it, so I decided to build my own version for Brazilian shops: in Portuguese, using the words people really use on the shop floor, and with each shop's own prices.

I'm not a shop owner or an estimator, so I never use my own numbers. Every price comes from the settings of each shop.

## Who I'm building it for

I decided to make two chat screens:

- **Customer screen:** for the person who needs a part. Dust AI answers their questions, reads their drawing, asks for what is missing and can calculate the weight of the raw material. It never gives a price and never makes promises for the shop.
- **Shop team screen:** for the estimator. Here Dust AI has the full calculator and builds the quote: material, machine hours, setup, taxes and margin, showing every step of the calculation.

## My main decision: the AI reads, the code calculates

AI models are great at understanding text and images, but they can make mistakes with numbers, and a wrong price is a real problem for a business. So I split the work in two:

1. The AI understands the request (text, photo or PDF drawing) and fills in a form: material, dimensions, quantity, machines and times.
2. A normal Python calculator does the math, using the values from the shop's settings file.
3. The calculation appears in a separate block written by the calculator, so the AI never retypes the numbers.


## What Dust AI can do today

- Chat with a warm tone for customers and a direct tone for the shop team.
- Read photos (JPG, PNG, WebP) and PDF drawings. It always starts by saying what it read, so the person can confirm it. You can also paste an image straight into the chat.
- Calculate the weight of bars, tubes and blocks in 26 materials, including plastics like acetal, nylon and PTFE. It also understands the names people use in the shop, like "teflon" or "inox alimentício".
- Build a full quote for the shop team, step by step.
- Turn an approved quote into a proposal page that can be saved as a PDF and sent to the customer. It only shows the selling price, never the costs.
- Show similar jobs the shop already approved (same material and close sizes), so the team can compare prices.
- Answer technical questions like "what is P20 steel?" or "what does h7 mean?", using a glossary of shop-floor terms I put together, without pushing the person to ask for a quote.

## How I stop the AI from making things up

My most important rule for this project is: **nothing invented**. These are some of the checks I put in the code:

- Every price in an answer has to come from the calculator or from the person. If it doesn't, the AI has to write the answer again.
- If the AI changes a value from the shop's settings (like the price of a machine hour), that number has to appear in what the person wrote. If not, the calculator refuses it.
- When someone sends a file, the answer has to say what was read, with the numbers, before asking anything else.
- On the customer screen, the weight is only calculated if the customer asks for it.
- If someone only says "ferro", Dust AI has to ask if it is carbon steel or cast iron before calculating, because the weight changes.
- If a material isn't in the shop's list, Dust AI can't swap it for a similar one. It has to ask for the price per kg.
- If Google's AI is too slow or overloaded, Dust AI switches to a backup model on its own.

## Technologies I used

- **Python** with **FastAPI** (web server) and **Pydantic** (data checking)
- **Google Gemini** (`gemini-3.5-flash`, with `gemini-3.5-flash-lite` as a backup), on the free plan
- **HTML, CSS and JavaScript** for the chat screen, designed for phones first
- **pytest**: 68 automated tests for the calculator, the tools, the instructions and the screens
- One settings file per shop, in **TOML** format

I built it with the help of Claude Code, an AI coding assistant. I made the product decisions, set the rules and tested the answers myself.

## How I tested it

Besides the automated tests, I created a set of conversations with the answers I expected: a pin, a bushing, a flange, a grinding job, a shaft and a mold part from a drawing used at SENAI (a Brazilian technical school). After every change, I ran all of them again and compared the prices with the expected ones. In my last run, every price matched.

All the prices in the project are **fictitious**. I made them up only for testing.

## What I learned

- **Writing a rule in the instructions is not enough.** Many times the AI ignored one of my rules ("say what you read in the drawing first") about half of the time. What worked was a check in the code that sends the answer back when the rule is broken.
- **Small details matter a lot in this field.** "h7" is a tolerance for a shaft and "H7" is for a hole. The AI mixed them up, so I added this to the glossary.
- **Free plans have real limits.** The free plan was sometimes slow, overloaded or out of quota. I added an automatic switch to a backup model, but the real solution is a paid plan.
- **Privacy comes first.** On the free plan, Google can use the conversations, so I only test with fictitious data and test drawings.
- **Every new feature needs a test.** Running the same conversations again after every change showed me problems I wouldn't have noticed.

## Where I am now

Dust AI is still a prototype. It runs on my computer and hasn't been used by a real shop yet. Before that, I need:

- a password for the shop team screen
- a paid AI plan, so real customer data stays private
- the real prices and machines of a partner shop

## My next steps

1. My first test with a real machine shop
2. A technical advisor for customers, with ideas to make a part cheaper
3. A visual identity for Dust AI
4. A clear list of what is still missing in a request
5. Saving the conversation history
6. A bigger knowledge base
7. WhatsApp integration
