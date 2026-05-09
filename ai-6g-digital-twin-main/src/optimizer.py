class RuleBasedOptimizer:
    def decide(self, sim):
        actions = []

        for user in sim.users:
            if user.sinr < 5:
                actions.append(("handover", user.id))

        return actions
