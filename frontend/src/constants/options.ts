import type { DietType } from "../types/api";

export const CITIES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
  "Pune",
] as const;

export const CUISINES = [
  "South Indian",
  "North Indian",
  "Chinese",
  "Biryani",
  "Street Food",
  "Healthy",
  "Seafood",
  "Desserts",
] as const;

export const DIETS: { value: DietType; label: string; desc: string }[] = [
  { value: "veg", label: "Vegetarian", desc: "Pure veg dishes only" },
  { value: "jain", label: "Jain", desc: "Strict Jain-friendly veg dishes" },
  { value: "eggetarian", label: "Eggetarian", desc: "Veg & egg dishes" },
  { value: "nonveg", label: "Non-Veg", desc: "All dishes allowed" },
];

export const ALLERGENS: { value: string; label: string }[] = [
  { value: "peanut", label: "Peanut" },
  { value: "tree_nut", label: "Tree Nut" },
  { value: "dairy", label: "Dairy" },
  { value: "gluten", label: "Gluten" },
  { value: "soy", label: "Soy" },
  { value: "egg", label: "Egg" },
  { value: "shellfish", label: "Shellfish" },
];

export const GENIE_WELCOME_MESSAGE =
  "Hi! I'm Genie, your personal food ordering assistant. Tell me what you're craving, and I'll find the perfect meal for you.";

export const GENIE_SUGGESTED_PROMPTS = [
  "Find spicy vegetarian food under ₹300.",
  "Show Jain-friendly food.",
  "Find food without peanuts.",
  "Order something that arrives within 30 minutes.",
];
