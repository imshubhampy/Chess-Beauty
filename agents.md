Build an algorithm that evaluates how beautiful a chess game is.

Traditional chess engines evaluate how objectively strong a move or position is. However, they do not directly measure the artistic quality of a game.

The Chess Beauty Index (CBI) aims to bridge this gap.

It analyzes a complete chess game and assigns a beauty score between 0 and 100 based on:

Tactical brilliance
Sacrificial beauty
Creativity and originality
Strategic depth
Piece harmony
Precision
Attacking artistry
Endgame mastery
The system should also identify the most beautiful moments in a game and explain why they are beautiful.

Chess strength and chess beauty are different concepts.

A game can be:

Strong but boring.
Weak but entertaining.
Tactically brilliant but strategically poor.
Quiet but positionally beautiful.
Both exceptionally strong and exceptionally beautiful.
The algorithm must avoid confusing playing strength with aesthetic quality.

Given a chess game in PGN format, the application should:

Parse the game.
Analyze every position and move.
Identify important tactical and strategic patterns.
Detect combinations and sacrifices.
Evaluate creativity and originality.
Identify beautiful sequences.
Calculate a final beauty score.
Generate an explanation of the game's artistic qualities.