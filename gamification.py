XP_PER_LESSON = 50
XP_PER_LEVEL = 100

BADGES = [
    (1000, "Python Master"),
    (500, "Code Warrior"),
    (200, "Python Explorer"),
    (0, "Beginner"),
]


def badge_for(xp):
    for threshold, name in BADGES:
        if xp >= threshold:
            return name
    return "Beginner"


def update_xp(user, points):
    user.xp = (user.xp or 0) + points
    user.level = (user.xp // XP_PER_LEVEL) + 1
    user.badge = badge_for(user.xp)
    return user
