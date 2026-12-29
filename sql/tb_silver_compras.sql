-- 1 linha por compra: a versão mais recente, com os problemas da origem sinalizados
create or replace table tb_silver_compras as
with atual as (
    select *
    from tb_bronze_compras
    where ts_publicacao >= date '2026-07-01'
    qualify row_number() over (partition by id_compra order by ts_atualizacao desc, ts_ingestao_utc desc) = 1
),
tratada as (
    select
        id_compra    as id_compra_pk,
        id_orgao     as id_orgao_fk,
        id_municipio as id_municipio_fk,
        -- um comprador pode ter vários CNPJs; órgãos municipais de cidades diferentes podem ter o mesmo nome
        upper(trim(nm_orgao)) || case
            when tp_esfera = 'M' and not contains(upper(strip_accents(nm_orgao)), upper(strip_accents(nm_municipio))) then ' (' || upper(nm_municipio) || ')'
            else '' end as nm_orgao,
        nm_municipio,
        case tp_esfera when 'M' then 'Municipal' when 'E' then 'Estadual' when 'F' then 'Federal' else 'Outros órgãos' end as tp_esfera,
        nm_modalidade,
        nm_categoria,
        nm_sistema_origem,
        -- o mesmo processo chega escrito de formas diferentes: '61.925/2026' e '61925/2026'
        ltrim(regexp_replace(upper(split_part(ds_processo, '/', 1)), '[^A-Z0-9]', '', 'g'), '0') as no_processo_limpo,
        nm_modalidade in ('Dispensa', 'Inexigibilidade') as st_contratacao_direta,
        nm_situacao in ('Revogada', 'Anulada')           as st_cancelada,
        coalesce(st_registro_preco, false)               as st_registro_preco,
        -- estimado 100 vezes maior que o contratado: erro de digitação ou resultado parcial. Fica fora das contas de valor
        coalesce(vl_contratado_brl > 0 and vl_estimado_brl >= 100 * vl_contratado_brl, false) as st_valor_suspeito,
        case when not st_valor_suspeito then nullif(vl_estimado_brl, 0) end as vl_estimado_brl,  -- zero significa "não informado"
        vl_estimado_brl                                  as vl_estimado_informado_brl,
        nullif(vl_contratado_brl, 0)                     as vl_contratado_brl,  -- vazio enquanto não há resultado
        nm_situacao = 'Suspensa'                         as st_suspensa,
        nm_modalidade like 'Pregão%' or nm_modalidade like 'Concorrência%' as st_disputa,
        cast(ts_publicacao as date)                      as dt_publicacao,
        ts_fim_proposta,
        ts_atualizacao
    from atual
),
-- a mesma compra publicada por dois sistemas: mesmo órgão, processo e valor, sistemas diferentes.
-- compara o nome do órgão, porque o CNPJ informado pode mudar de um sistema para o outro
grupo as (
    select
        *,
        count(distinct nm_sistema_origem) over g > 1 and vl_estimado_brl is not null and no_processo_limpo <> '' as st_publicada_em_dois_sistemas,
        -- fica o registro válido e com resultado; no empate, o mais antigo
        first_value(nm_sistema_origem) over (g order by st_cancelada, vl_contratado_brl is null, dt_publicacao, id_compra_pk) as nm_sistema_mantido
    from tratada
    window g as (partition by nm_orgao, no_processo_limpo, vl_estimado_brl)
)
select
    * exclude (st_publicada_em_dois_sistemas, nm_sistema_mantido),
    st_publicada_em_dois_sistemas and nm_sistema_origem <> nm_sistema_mantido as st_repetida,
    not st_cancelada and not st_repetida as st_valida
from grupo;
