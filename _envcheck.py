import kaggle_environments
from kaggle_environments import make
print("ver", getattr(kaggle_environments, "__version__", "n/a"))
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 1})
print("ENV OK", type(env).__name__)
