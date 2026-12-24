# Native command routing check · daloradius #836

[The owner's test command](https://github.com/lirantal/daloradius/issues/836#issuecomment-8045940812) started native instance `cmy21aao02swphklfg1u0f2vs`. Overcut completed the instance. Both diagnostic workers used the draft's binding logic with extra restrictions to the synthetic case. Both independently matched the GHSA, repository, actor, issue number and comment ID and read the unpublished draft through the issue automation PAT.

- [Authorization](https://app.overcut.ai/r/7719f407-32ff-4bda-84d4-c31af527f04b) returned bound.
- [Scope](https://app.overcut.ai/r/9f98a840-d719-4bdb-b38c-4b32f1737717) returned unclear as expected without policy evidence.

The saved exports are test fixtures outside the production rebuild set. This validates two workers and the supervisor handoff only. All three diagnostic objects were deactivated and the worker secret bindings removed. The tracking issue and dummy advisory were closed. The advisory had no CVE and no publication timestamp.

Opening the issue also launched Issue to PR Implementation. Its instance `cmy219vq62sw5hklf7kcpwmze` was cancelled. Exclude tracking issues at creation before wider use. Public commands disclose the identifier and status comments can expose progress. Use synthetic data only until confidential routing is qualified.
