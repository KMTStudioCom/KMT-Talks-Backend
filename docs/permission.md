# Permission

how does the permission work?

## TL;DR

The whole permission are base on three things: `group`, `role` and `action`. `role` have permited to do specific `action`, and User will be assigned some `role` in different `group`.

You should notice that, `Global` are just a special group with group id `0`.

-----

there are 3 level of permission, `Global`, `group` and `course`. Roles exist in `Global` and `group` level, and each Role will have their own action that permit to do.

for example, `GLOBAL_ADMIN` will have all permission, therefore it can do action like: `UPLOAD_VIDEO`, `CREATE_GROUP` and `DELETE_COMMENT`.

While `GROUP_ADMIN` will not able to do action like `CREATE_GROUP`, but still can do `UPLOAD_VIDEO` and `DELETE_COMMENT`, because this two action belong to `GROUP_ADMIN`.

-------

## pre-configed role

### Global:

|role name | role id | description|
|----|----|----|
| GLOBAL_ADMIN | 2 | the one that have all the permission. |
| view | 1 | all user will have this basic role to view any contents.|

### group

|role name | role id | description|
|----|----|----|
| GROUP_ADMIN | 2 | the one that have all the permission inside the group, but dont have the delete permissioin. |
| view | 1 | useless when the view scope of group are set to public. |

------


## default action on each default role

###