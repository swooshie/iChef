"""Short cooking guides for the planner's starter menu. Quantities are suggestions."""
STEPS = {
    "Warm oatmeal": (
        "Use the water ratio and cooking time on your oats package. Steel-cut oats may take longer.",
        "Cook one serving, stirring until creamy. Add a splash of water to loosen if needed."),
    "Overnight oats": (
        "Use rolled oats suitable for overnight soaking. Mix half a cup with half a cup of milk in a jar.",
        "Cover and refrigerate overnight. Stir in the morning and thin with milk if needed."),
    "Chocolate banana shake": (
        "Peel and slice a banana.", "Blend with a cup of cold chocolate milk until smooth."),
    "Nutella banana toast": (
        "Toast a slice of bread.", "Spread with Nutella and top with sliced banana."),
    "Steamed rice": (
        "Rinse half a cup of rice until the water runs mostly clear.",
        "Use the water ratio on your rice package. Bring to a simmer, cover and cook on low until tender.",
        "Rest covered for 5 minutes, then fluff with a fork."),
    "Cumin carrot salad": (
        "Peel and grate one large carrot into a bowl.",
        "Mix a teaspoon of oil with a quarter teaspoon of cumin powder. Toss with the carrot and let it sit for 5 minutes."),
    "Butter toast": ("Toast two slices of bread until golden at the edges.",
                     "Spread a teaspoon of butter on each slice while warm. Cut into strips for dipping."),
    "Egg toast": ("Toast a slice of bread. Melt a teaspoon of butter in a small pan.",
                  "Crack in an egg. Cook until the white and yolk are firm, then slide it onto the toast."),
    "French toast": ("Whisk one egg with two tablespoons of milk. Dip two slices of bread briefly on each side.",
                     "Heat a teaspoon of butter over medium heat. Cook both sides until golden and the egg is set throughout."),
    "Banana milkshake": ("Peel and slice one ripe banana.", "Blend with one cup of cold milk until smooth."),
    "Apple and banana bowl": ("Wash and dice an apple, removing the core.", "Slice a peeled banana and toss gently with the apple."),
    "Butter-sauteed apples": ("Core and thinly slice one apple.", "Melt a teaspoon of butter and cook the slices over medium heat until tender and golden."),
    "Besan chilla": ("Whisk half a cup of besan with a pinch of turmeric and enough water for a pourable batter.",
                     "Stir in two tablespoons of finely chopped onion. Spread a thin layer in a lightly oiled hot pan.",
                     "Flip when the edges lift and cook the second side until the center is cooked through."),
    "Egg bhurji": ("Soften half a chopped onion in a teaspoon of oil.",
                   "Stir in a pinch each of cumin powder and turmeric. Add two beaten eggs.",
                   "Fold gently over medium heat until the eggs are set."),
    "Carrot upma": ("Soften two tablespoons each of chopped onion and grated carrot in a little oil.",
                    "Bring one cup of water to a simmer in the pan. Slowly sprinkle in a third cup of roasted upma flour while stirring.",
                    "Cover and cook on low until tender, then fluff."),
    "Vegetable omelette": ("Finely chop a little onion and grate half a carrot. Soften both in a teaspoon of oil.",
                           "Pour over two beaten eggs. Cook on low until set throughout, then fold."),
    "Egg curry with rice": ("Cook half a cup of rice according to its package. Hard-boil two eggs, peel and halve them.",
                            "Brown half a chopped onion in oil. Stir in egg curry masala according to its label.",
                            "Add half a cup of water and simmer until thickened. Warm the eggs in the sauce and serve with rice."),
    "Carrot and egg fried rice": ("Cook half a cup of rice using the package directions and fluff it.",
                                  "Stir-fry one diced carrot in oil. Push it aside and scramble two eggs until set.",
                                  "Add the rice and toss over high heat until evenly mixed."),
    "Moong dal khichdi": ("Drain the soaked moong and rinse the rice. Use a quarter cup each of dry dal and rice per serving.",
                          "Warm a pinch of turmeric in oil. Add the rice, dal and two cups of water.",
                          "Simmer covered until the grains and lentils are soft. Add water as needed."),
    "Dal rice": ("Rinse a quarter cup of lentils. Simmer with a pinch of turmeric and a cup of water until tender.",
                 "Meanwhile cook half a cup of rice following the packet directions.",
                 "Warm cumin powder briefly in a little oil, stir into the dal and spoon over the rice."),
    "Vegetable pulao": ("Rinse half a cup of rice. Soften chopped onion, carrots and beans in a little oil.",
                        "Stir in cumin powder and rice. Add water following the rice package directions.",
                        "Cover and simmer until the rice and vegetables are tender. Fluff before serving."),
    "Cumin cauliflower stir-fry": ("Warm a teaspoon of oil with a pinch each of turmeric and cumin powder.",
                                   "Add a cup of florets and a splash of water. Cover until tender, following package instructions for frozen cauliflower.",
                                   "Uncover and stir-fry until the edges brown."),
    "Chili broccoli": ("Cook one cup of broccoli until tender, following package instructions for frozen florets. Drain well.",
                       "Warm oil with a pinch of chili flakes. Toss the broccoli in the pan until lightly browned."),
    "French bean and carrot saute": ("Slice a carrot thinly and cut a handful of beans into short lengths.",
                                     "Saute in a little oil. Add a splash of water and cover until tender, following any frozen vegetable directions.",
                                     "Uncover and toss until the water evaporates."),
    "Scrambled eggs": ("Beat two eggs until uniform. Melt a teaspoon of butter over low heat.",
                       "Pour in the eggs and gently fold them from the edges until set throughout."),
    "Boiled eggs": ("Cover two eggs with water in a small pot. Bring to a gentle boil.",
                    "Simmer for about 10 to 12 minutes until both yolks and whites are firm. Cool in cold water and peel."),
    "Cumin rice": ("Cook half a cup of rice according to the packet directions.",
                   "Warm a teaspoon of oil and stir in a quarter teaspoon of cumin powder for a few seconds.",
                   "Fold in the cooked rice and fluff gently."),
    "Chicken and rice skillet": ("Cook half a cup of rice according to the packet directions.",
                                 "Soften half a chopped onion in oil. Add bite-size chicken pieces and brown on all sides.",
                                 "Check the thickest pieces reach 165 F (74 C) with a food thermometer. Fold in the cooked rice."),
    "Shrimp and broccoli saute": ("Cook a cup of broccoli following the packet instructions and drain.",
                                  "Saute peeled shrimp in oil until firm, pearly and opaque throughout. Toss with the broccoli."),
}


def recipe_card(item, ctx, detail):
    notes = None
    if item.source == "saved recipe":
        saved = next(r for r in ctx["recipes"] if r["dish"] == item.dish)
        steps = saved["method"].splitlines()
        notes = saved.get("taste_notes")
    elif item.source in ("takeout", "leftover"):
        steps = ["This is already prepared. Follow the storage and reheating directions for this dish."]
    else:
        steps = STEPS[item.dish]
    return dict(dish=item.dish, timing=detail, ingredients=item.ingredients,
                steps=steps, notes=notes, source=item.source)
