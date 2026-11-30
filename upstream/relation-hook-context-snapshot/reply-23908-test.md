I don't think this exercises the original failure. With the sink stopped
for both writes, the charm last read A and the current value is still A.
It's fine to run another hook here, but convergence doesn't require it.
Deleting the output file proves a fresh hook ran, not that the charm had
acted on B and needed to correct its state.

The case I'd like to cover is a hook selected for A that reads and acts on
B, with the bag reverting to A before Juju acknowledges the hook for A.
When the resolver next sees the restored A, the old hash-based code can
skip the follow-up even though the charm acted on B. The assertion I'd
want is that a follow-up hook actually reads A.

I'd keep this as restart coverage. I reproduced the missed follow-up with
real settings writes on the old code, and here's a possible unit test for
the ordering. It supplies revisions explicitly; the state-layer ABA test
covers allocating the fresh revision. I wouldn't block the PR on adding it.

<details>
<summary>Suggested unit-test diff</summary>

```diff
diff --git a/internal/worker/uniter/relation/settings_convergence_test.go b/internal/worker/uniter/relation/settings_convergence_test.go
new file mode 100644
index 0000000000..7a8d171ba0
--- /dev/null
+++ b/internal/worker/uniter/relation/settings_convergence_test.go
@@ -0,0 +1,77 @@
+// Copyright 2026 Canonical Ltd.
+// Licensed under the AGPLv3, see LICENCE file for details.
+
+package relation_test
+
+import (
+	stdcontext "context"
+
+	"github.com/juju/tc"
+
+	"github.com/juju/juju/core/life"
+	"github.com/juju/juju/domain/deployment/charm/hooks"
+	loggertesting "github.com/juju/juju/internal/logger/testing"
+	"github.com/juju/juju/internal/worker/uniter/hook"
+	"github.com/juju/juju/internal/worker/uniter/operation"
+	"github.com/juju/juju/internal/worker/uniter/relation"
+	"github.com/juju/juju/internal/worker/uniter/remotestate"
+	"github.com/juju/juju/internal/worker/uniter/resolver"
+	"github.com/juju/juju/internal/worker/uniter/runner/context"
+	"github.com/juju/juju/rpc/params"
+)
+
+func (s *mockRelationResolverSuite) TestHookReadsIntermediateSettingsBeforeRevert(c *tc.C) {
+	const (
+		relationID = 1
+		remoteUnit = "wordpress/0"
+	)
+	defer s.setupMocks(c).Finish()
+
+	acknowledged := relation.NewState(relationID)
+	acknowledged.Members[remoteUnit] = 1
+	s.expectIsKnown(relationID)
+	s.expectIsImplicitFalse(relationID)
+	s.mockRelStTracker.EXPECT().IsPeerRelation(relationID).Return(false, nil).AnyTimes()
+	s.mockRelStTracker.EXPECT().State(relationID).Return(acknowledged, nil).Times(2)
+
+	r := s.newRelationResolver(c, s.mockRelStTracker, s.mockSupDestroyer)
+	local := resolver.LocalState{State: operation.State{Kind: operation.Continue}}
+	nextHook := func(version int64) hook.Info {
+		remote := remotestate.Snapshot{
+			Relations: map[int]remotestate.RelationSnapshot{
+				relationID: {Life: life.Alive, Members: map[string]int64{remoteUnit: version}},
+			},
+		}
+		s.expectSyncScopes(c, remote)
+		op, err := r.NextOp(c.Context(), local, remote, &mockOperations{})
+		c.Assert(err, tc.ErrorIsNil)
+		hi := op.(*mockOperation).HookInfo()
+		c.Assert(hi.Kind, tc.Equals, hooks.RelationChanged)
+		c.Assert(hi.RemoteUnit, tc.Equals, remoteUnit)
+		c.Check(hi.ChangeVersion, tc.Equals, version)
+		return hi
+	}
+
+	token := "A"
+	cache := context.NewRelationCache(func(_ stdcontext.Context, name string) (params.Settings, error) {
+		c.Check(name, tc.Equals, remoteUnit)
+		return params.Settings{"token": token}, nil
+	}, []string{remoteUnit})
+
+	first := nextHook(2)
+	cache.InvalidateMember(first.RemoteUnit)
+	token = "B"
+	settings, err := cache.Settings(c.Context(), first.RemoteUnit)
+	c.Assert(err, tc.ErrorIsNil)
+	c.Check(settings["token"], tc.Equals, "B")
+
+	token = "A"
+	acknowledged.UpdateStateForHook(first, loggertesting.WrapCheckLog(c))
+
+	// Deliver only the restored A; the resolver never gets a snapshot for B.
+	second := nextHook(4)
+	cache.InvalidateMember(second.RemoteUnit)
+	settings, err = cache.Settings(c.Context(), second.RemoteUnit)
+	c.Assert(err, tc.ErrorIsNil)
+	c.Check(settings["token"], tc.Equals, "A")
+}
```

</details>
